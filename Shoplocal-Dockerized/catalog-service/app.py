from flask import Flask, jsonify, request
import pymysql
import pymysql.cursors
import os

app = Flask(__name__)

DB_HOST = os.environ.get("DB_HOST", "localhost")
DB_USER = os.environ.get("DB_USER", "root")
DB_PASSWORD = os.environ.get("DB_PASSWORD", "root@123")
DB_NAME = os.environ.get("DB_NAME", "shoplocal")
DB_PORT = int(os.environ.get("DB_PORT", 3306))
PORT = int(os.environ.get("PORT", 5001))


def get_db_connection(autocommit=False):
    return pymysql.connect(
        host=DB_HOST,
        user=DB_USER,
        password=DB_PASSWORD,
        database=DB_NAME,
        port=DB_PORT,
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=autocommit,
    )


@app.get("/health")
def health():
    return jsonify({"service": "catalog", "status": "ok"})


@app.get("/categories")
def categories():
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "SELECT DISTINCT category FROM products WHERE status = %s ORDER BY category",
            ("active",),
        )
        data = [row["category"] for row in cursor.fetchall()]
        return jsonify({"success": True, "categories": data})
    finally:
        cursor.close()
        conn.close()


@app.get("/products")
def products():
    category = request.args.get("category")
    include_inactive = request.args.get("include_inactive", "0") == "1"
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        if category and include_inactive:
            cursor.execute("SELECT * FROM products WHERE category = %s ORDER BY created_at DESC", (category,))
        elif category:
            cursor.execute(
                "SELECT * FROM products WHERE category = %s AND status = %s ORDER BY created_at DESC",
                (category, "active"),
            )
        elif include_inactive:
            cursor.execute("SELECT * FROM products ORDER BY created_at DESC")
        else:
            cursor.execute("SELECT * FROM products WHERE status = %s ORDER BY created_at DESC", ("active",))

        rows = cursor.fetchall()
        for row in rows:
            row["price"] = float(row["price"])
        return jsonify({"success": True, "products": rows})
    finally:
        cursor.close()
        conn.close()


@app.get("/products/<int:product_id>")
def product(product_id: int):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT * FROM products WHERE id = %s", (product_id,))
        row = cursor.fetchone()
        if not row:
            return jsonify({"success": False, "error": "Product not found"}), 404
        row["price"] = float(row["price"])
        return jsonify({"success": True, "product": row})
    finally:
        cursor.close()
        conn.close()


@app.post("/products")
def create_product():
    data = request.get_json() or {}
    required = ["name", "description", "price", "category", "stock", "low_stock_threshold"]
    if not all(k in data for k in required):
        return jsonify({"success": False, "error": "Missing required fields"}), 400

    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            INSERT INTO products
            (name, description, price, category, stock, low_stock_threshold, image_url, status)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                data["name"],
                data["description"],
                data["price"],
                data["category"],
                data["stock"],
                data["low_stock_threshold"],
                data.get("image_url"),
                data.get("status", "active"),
            ),
        )
        conn.commit()
        return jsonify({"success": True, "product_id": cursor.lastrowid})
    except Exception as exc:
        conn.rollback()
        return jsonify({"success": False, "error": str(exc)}), 500
    finally:
        cursor.close()
        conn.close()


@app.put("/products/<int:product_id>")
def update_product(product_id: int):
    data = request.get_json() or {}
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT * FROM products WHERE id = %s", (product_id,))
        product = cursor.fetchone()
        if not product:
            return jsonify({"success": False, "error": "Product not found"}), 404

        cursor.execute(
            """
            UPDATE products
            SET name=%s, description=%s, price=%s, category=%s, stock=%s,
                low_stock_threshold=%s, image_url=%s, status=%s, updated_at=NOW()
            WHERE id=%s
            """,
            (
                data.get("name", product.get("name")),
                data.get("description", product.get("description")),
                data.get("price", product.get("price")),
                data.get("category", product.get("category")),
                data.get("stock", product.get("stock")),
                data.get("low_stock_threshold", product.get("low_stock_threshold")),
                data.get("image_url", product.get("image_url")),
                data.get("status", product.get("status")),
                product_id,
            ),
        )
        conn.commit()
        return jsonify({"success": True})
    except Exception as exc:
        conn.rollback()
        return jsonify({"success": False, "error": str(exc)}), 500
    finally:
        cursor.close()
        conn.close()


@app.delete("/products/<int:product_id>")
def delete_product(product_id: int):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("UPDATE products SET status = %s WHERE id = %s", ("inactive", product_id))
        conn.commit()
        if cursor.rowcount == 0:
            return jsonify({"success": False, "error": "Product not found"}), 404
        return jsonify({"success": True})
    except Exception as exc:
        conn.rollback()
        return jsonify({"success": False, "error": str(exc)}), 500
    finally:
        cursor.close()
        conn.close()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=PORT, debug=True)
