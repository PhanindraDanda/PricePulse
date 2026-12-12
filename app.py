from flask import Flask, jsonify, request, render_template
from flask_cors import CORS
from tracker import init_db, add_product, list_products, get_product, get_history, delete_product, check_product, run_tracker
import os

app = Flask(__name__)
CORS(app)
init_db()

@app.get("/")
def dashboard():
    return render_template("index.html")

@app.get("/api/health")
def health():
    return jsonify({"status": "ok", "service": "PricePulse API"})

@app.get("/api/products")
def products():
    return jsonify(list_products())

@app.post("/api/products")
def create_product():
    data = request.get_json(silent=True) or {}
    required = ["title", "url", "target_price", "user_email"]
    missing = [key for key in required if not data.get(key)]
    if missing:
        return jsonify({"error": "Missing fields: " + ", ".join(missing)}), 400
    try:
        product_id = add_product(
            title=str(data["title"]).strip(),
            url=str(data["url"]).strip(),
            target_price=float(data["target_price"]),
            user_email=str(data["user_email"]).strip(),
            currency=str(data.get("currency", "GBP")).upper()
        )
        return jsonify(get_product(product_id)), 201
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500

@app.get("/api/products/<int:product_id>")
def product_detail(product_id):
    product = get_product(product_id)
    if not product:
        return jsonify({"error": "Product not found"}), 404
    return jsonify(product)

@app.get("/api/products/<int:product_id>/history")
def product_history(product_id):
    return jsonify(get_history(product_id))

@app.post("/api/products/<int:product_id>/check")
def check_now(product_id):
    try:
        result = check_product(product_id)
        return jsonify(result), (200 if result.get("ok") else 422)
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500

@app.post("/api/run-checks")
def check_all():
    return jsonify(run_tracker())

@app.delete("/api/products/<int:product_id>")
def remove_product(product_id):
    if not delete_product(product_id):
        return jsonify({"error": "Product not found"}), 404
    return jsonify({"deleted": True})

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.getenv("PORT", "5000")), debug=True)
