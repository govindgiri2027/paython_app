import os
import requests
from flask import Flask, jsonify

app = Flask(__name__)

PORT = int(os.environ.get("PORT", 5005))
CATALOG_SERVICE_URL = os.environ.get("CATALOG_SERVICE_URL", "http://127.0.0.1:5001")
INVENTORY_SERVICE_URL = os.environ.get("INVENTORY_SERVICE_URL", "http://127.0.0.1:5003")
TIMEOUT_SECONDS = int(os.environ.get("TIMEOUT_SECONDS", 5))


@app.get("/health")
def health():
    return jsonify({"service": "admin", "status": "ok"})


@app.get("/dashboard/summary")
def dashboard_summary():
    products = requests.get(f"{CATALOG_SERVICE_URL}/products?include_inactive=1", timeout=TIMEOUT_SECONDS).json().get("products", [])
    low_stock = requests.get(f"{INVENTORY_SERVICE_URL}/inventory/low-stock", timeout=TIMEOUT_SECONDS).json().get("products", [])
    return jsonify(
        {
            "success": True,
            "stats": {
                "total_products": len(products),
                "low_stock_count": len(low_stock),
            },
        }
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=PORT, debug=True)
