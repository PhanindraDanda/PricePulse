# PricePulse — Smart Price Tracking & Notification Utility

A full-stack educational project built from the supplied project specification:
- Python Requests + BeautifulSoup product-page parser
- SQLite product catalogue and timestamped price history
- Flask JSON REST API
- Responsive Tailwind CSS dashboard with Chart.js price history
- Optional SMTP email alerts when observed price is at or below a target

## 1. Requirements
- Python 3.10+
- VS Code (recommended)
- Internet connection for retailer page checks and CDN assets

## 2. Run locally (Mac / Windows)
Open a terminal in this folder.

### macOS / Linux
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

### Windows PowerShell
```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
py app.py
```

Open http://127.0.0.1:5000

The SQLite database `pricepulse.db` is created automatically on first run.

## 3. Add and track a product
In the dashboard, enter:
- Product name
- Product page URL
- Target price
- Currency (GBP/USD/EUR/INR)
- Email address for alerts

Click **Add to watchlist**, then **Check now**. A successful check stores a price snapshot and updates the chart.

## 4. API endpoints
| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | Service health |
| GET | `/api/products` | List tracked products |
| POST | `/api/products` | Add a product |
| GET | `/api/products/<id>` | Product details |
| GET | `/api/products/<id>/history` | Price history |
| POST | `/api/products/<id>/check` | Check one product now |
| POST | `/api/run-checks` | Check all products |
| DELETE | `/api/products/<id>` | Delete product and history |

Example POST body:
```json
{
  "title": "Wireless headphones",
  "url": "https://example.com/product",
  "target_price": 199.00,
  "user_email": "you@example.com",
  "currency": "GBP"
}
```

## 5. Configure email alerts (optional)
Copy `.env.example` to `.env` and set SMTP credentials, or export the variables in your terminal. This starter app does not automatically load `.env`; install `python-dotenv` and add `load_dotenv()` if you want automatic `.env` loading, or export the variables directly.

For Gmail, use a Google App Password (not your normal account password). Never commit SMTP credentials to GitHub.

If SMTP is not configured, the app still detects that the target condition was met and logs a warning; it does not send an email.

## 6. Important scraping limitations
This project includes a **generic best-effort parser** that checks JSON-LD Product offers, common price metadata, and a small set of generic selectors. Retailers use different page structures, dynamic JavaScript, anti-bot systems, regional pricing, cookies, and changing markup. Therefore:
- A URL being accepted does not guarantee that its price can be scraped.
- Amazon/eBay/Walmart may block automated requests or require retailer-specific permitted APIs/adapters.
- A failed extraction is reported instead of inventing a price.
- Before scraping a retailer, review its terms, robots policy, and permitted access methods. Prefer official APIs or affiliate/product feeds where available.
- This educational starter does not claim universal live retailer coverage.

## 7. Current implementation status
Implemented in this codebase:
- Product create/list/detail/delete
- SQLite price history
- Manual per-product and all-product checks
- Generic metadata/HTML price extraction
- Target comparison
- Optional SMTP alert
- Responsive dashboard and interactive chart

Not yet implemented:
- Background scheduler (checks are manual through the dashboard/API)
- User accounts/authentication
- Multi-retailer adapter framework beyond generic parser
- Production deployment hardening, rate limiting, CSRF protection, and secret management UI
- Automated integration tests

## 8. Suggested next development milestones
1. Add retailer-specific adapters only for sites and methods that permit access.
2. Add a scheduler (e.g. APScheduler) with per-product check intervals and request throttling.
3. Add test fixtures and unit tests for parsers, API routes, and alert conditions.
4. Add authentication and per-user product ownership before public deployment.
5. Deploy with persistent storage and environment variables; do not use ephemeral local SQLite storage on hosts that discard files.
