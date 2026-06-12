import os
from flask import Flask, jsonify
from recommendation_engine import RecommendationEngine
from dotenv import load_dotenv
load_dotenv()
app = Flask(__name__)

DB_HOST = os.environ.get("DB_HOST", "localhost")
DB_USER = os.environ.get("DB_USER", "root")
DB_PASSWORD = os.environ.get("DB_PASSWORD", "p@ssw0rd")
DB_NAME = os.environ.get("DB_NAME", "shoplocal")
DB_PORT = int(os.environ.get("DB_PORT", 3306))
PORT = int(os.environ.get("PORT", 5004))

engine = RecommendationEngine(
    {
        "host": DB_HOST,
        "user": DB_USER,
        "password": DB_PASSWORD,
        "database": DB_NAME,
        "port": DB_PORT,
    }
)


@app.get("/health")
def health():
    return jsonify({"service": "recommendation", "status": "ok"})


@app.get("/recommendations/<int:product_id>")
def recommendations(product_id: int):
    data = engine.get_recommendations(product_id=product_id, limit=4)
    for row in data:
        if "price" in row:
            row["price"] = float(row["price"])
    return jsonify({"success": True, "recommendations": data})


@app.get("/trending")
def trending():
    data = engine.get_trending_products(limit=10)
    for row in data:
        if "price" in row:
            row["price"] = float(row["price"])
    return jsonify({"success": True, "products": data})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=PORT, debug=True)
