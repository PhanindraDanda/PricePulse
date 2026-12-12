"""
PricePulse core: SQLite persistence, page parsing, price checks and optional email alerts.
Use only on sites whose terms and robots policies permit automated access.
"""
import os, re, sqlite3, logging, smtplib
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))
from datetime import datetime, timezone
from email.message import EmailMessage
from urllib.parse import urlparse
import requests
from bs4 import BeautifulSoup

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.getenv("PRICEPULSE_DB", os.path.join(BASE_DIR, "pricepulse.db"))
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
HEADERS = {"User-Agent": "PricePulseDemo/1.0 (+personal price tracking; contact: admin@example.com)"}
CURRENCY_SYMBOLS = {"GBP": "£", "USD": "$", "EUR": "€", "INR": "₹"}

def connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    with connect() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS products (
            product_id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL, url TEXT NOT NULL UNIQUE,
            target_price REAL NOT NULL CHECK(target_price >= 0),
            user_email TEXT NOT NULL, currency TEXT NOT NULL DEFAULT 'GBP',
            created_at TEXT NOT NULL, last_checked TEXT, last_error TEXT,
            alert_sent_for_price REAL
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS price_logs (
            log_id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_id INTEGER NOT NULL REFERENCES products(product_id) ON DELETE CASCADE,
            price REAL NOT NULL, logged_at TEXT NOT NULL, source TEXT NOT NULL DEFAULT 'scrape'
        )""")

def rowdict(row):
    return dict(row) if row else None

def add_product(title, url, target_price, user_email, currency="GBP"):
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("Enter a valid http:// or https:// product URL.")
    if target_price < 0:
        raise ValueError("Target price must be zero or greater.")
    if "@" not in user_email:
        raise ValueError("Enter a valid email address.")
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO products(title,url,target_price,user_email,currency,created_at) VALUES(?,?,?,?,?,?)",
            (title, url, target_price, user_email, currency, datetime.now(timezone.utc).isoformat())
        )
        return cur.lastrowid

def list_products():
    with connect() as conn:
        rows = conn.execute("""SELECT p.*,
            (SELECT price FROM price_logs l WHERE l.product_id=p.product_id ORDER BY log_id DESC LIMIT 1) AS current_price,
            (SELECT COUNT(*) FROM price_logs l WHERE l.product_id=p.product_id) AS history_count
            FROM products p ORDER BY p.product_id DESC""").fetchall()
        return [rowdict(r) for r in rows]

def get_product(product_id):
    with connect() as conn:
        return rowdict(conn.execute("""SELECT p.*,
            (SELECT price FROM price_logs l WHERE l.product_id=p.product_id ORDER BY log_id DESC LIMIT 1) AS current_price
            FROM products p WHERE p.product_id=?""", (product_id,)).fetchone())

def get_history(product_id):
    with connect() as conn:
        rows = conn.execute("SELECT price, logged_at AS timestamp, source FROM price_logs WHERE product_id=? ORDER BY log_id ASC", (product_id,)).fetchall()
        return [rowdict(r) for r in rows]

def delete_product(product_id):
    with connect() as conn:
        cur = conn.execute("DELETE FROM products WHERE product_id=?", (product_id,))
        return cur.rowcount > 0


def parse_price(text):
    if not text:
        return None

    cleaned = re.sub(r"<[^>]+>", " ", str(text))
    cleaned = cleaned.replace(",", "")

    match = re.search(r"(\d+(?:\.\d{1,2})?)", cleaned)

    return float(match.group(1)) if match else None




def scrape_product(url):
    """Extract product title and price from a product page."""
    try:
        response = requests.get(
            url,
            headers=HEADERS,
            timeout=20
        )
        response.raise_for_status()

        soup = BeautifulSoup(response.text, "html.parser")

        title_tag = soup.find("title")
        title = title_tag.get_text(strip=True) if title_tag else "Unknown Product"

        # Books to Scrape price
        price_tag = soup.select_one(".price_color")

        # Try common product price metadata
        if not price_tag:
            price_tag = soup.select_one(
                '[itemprop="price"], .product-price, .price'
            )

        price = parse_price(price_tag.get_text(strip=True)) if price_tag else None

        if price is None:
            meta_tag = soup.find("meta", attrs={"itemprop": "price"})
            if meta_tag:
                price = parse_price(meta_tag.get("content", ""))

        if price is None:
            raise ValueError("Price not found. This retailer may need a dedicated adapter.")

        return {
            "title": title,
            "price": price,
            "source": "HTML price element"
        }

    except requests.RequestException as exc:
        raise RuntimeError(f"Could not fetch product page: {exc}") from exc


def send_alert(product, price):
    host = os.getenv("SMTP_HOST")
    user = os.getenv("SMTP_USER")
    password = os.getenv("SMTP_PASSWORD")

    if not all([host, user, password]):
        logging.warning("SMTP is not configured; no email was sent.")
        return False

    msg = EmailMessage()
    currency = product["currency"]
    symbol = CURRENCY_SYMBOLS.get(currency, currency + " ")

    msg["Subject"] = f"PricePulse alert: {product['title']} reached your target"
    msg["From"] = user
    msg["To"] = product["user_email"]

    msg.set_content(
        f"Good news! {product['title']} is now {symbol}{price:.2f}.\n"
        f"Your target: {symbol}{product['target_price']:.2f}\n"
        f"Product: {product['url']}\n\nPricePulse"
    )

    with smtplib.SMTP(host, int(os.getenv("SMTP_PORT", "587")), timeout=20) as server:
        server.ehlo()
        server.starttls()
        server.ehlo()
        server.login(user, password)
        server.send_message(msg)

    return True


def check_product(product_id):
    product = get_product(product_id)
    if not product:
        return {"ok": False, "error": "Product not found"}
    try:
        result = scrape_product(product["url"])
        price = result["price"]
        now = datetime.now(timezone.utc).isoformat()
        with connect() as conn:
            conn.execute("INSERT INTO price_logs(product_id,price,logged_at,source) VALUES(?,?,?,?)",
                         (product_id, price, now, result.get("source", "scrape")))
            conn.execute("UPDATE products SET last_checked=?, last_error=NULL WHERE product_id=?", (now, product_id))
        alert_sent = False
        if price <= product["target_price"] and product.get("alert_sent_for_price") != price:
            try:
                alert_sent = send_alert(product, price)
            except Exception as exc:
                logging.exception("Email alert failed")
                return {"ok": True, "price": price, "alert_condition": True, "email_sent": False, "warning": str(exc)}
            if alert_sent:
                with connect() as conn:
                    conn.execute("UPDATE products SET alert_sent_for_price=? WHERE product_id=?", (price, product_id))
        return {"ok": True, "price": price, "title_detected": result.get("title"), "source": result.get("source"),
                "alert_condition": price <= product["target_price"], "email_sent": alert_sent}
    except Exception as exc:
        with connect() as conn:
            conn.execute("UPDATE products SET last_checked=?, last_error=? WHERE product_id=?",
                         (datetime.now(timezone.utc).isoformat(), str(exc), product_id))
        return {"ok": False, "error": str(exc)}

def run_tracker():
    results = []
    for product in list_products():
        results.append({"product_id": product["product_id"], **check_product(product["product_id"])})
    return {"checked": len(results), "results": results}

if __name__ == "__main__":
    init_db()
    print(run_tracker())
