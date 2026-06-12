from flask import Flask, jsonify, request
import pymysql
from dotenv import load_dotenv
import pymysql.cursors
import os
load_dotenv()
app = Flask(__name__)

DB_HOST = os.environ.get("DB_HOST", "localhost")
DB_USER = os.environ.get("DB_USER", "root")
DB_PASSWORD = os.environ.get("DB_PASSWORD", "p@ssw0rd")
DB_NAME = os.environ.get("DB_NAME", "shoplocal")
DB_PORT = int(os.environ.get("DB_PORT", 3306))
PORT = int(os.environ.get("PORT", 5003))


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


def _update_inventory(cursor, product_id, quantity_change, change_type, reference_type=None, reference_id=None, notes=None):
    cursor.execute("SELECT stock FROM products WHERE id = %s FOR UPDATE", (product_id,))
    row = cursor.fetchone()
    if not row:
        return False, "Product not found"

    previous_stock = row["stock"]
    new_stock = previous_stock + int(quantity_change)
    if new_stock < 0:
        return False, "Insufficient stock"

    cursor.execute("UPDATE products SET stock = %s WHERE id = %s", (new_stock, product_id))
    cursor.execute(
        """
        INSERT INTO inventory_log
        (product_id, change_type, quantity_change, previous_stock, new_stock,
         reference_type, reference_id, notes, created_by, created_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, NULL, NOW())
        """,
        (
            product_id,
            change_type,
            quantity_change,
            previous_stock,
            new_stock,
            reference_type,
            reference_id,
            notes,
        ),
    )
    if new_stock == 0:
        cursor.execute("UPDATE products SET status = %s WHERE id = %s", ("out_of_stock", product_id))
    elif previous_stock == 0 and new_stock > 0:
        cursor.execute("UPDATE products SET status = %s WHERE id = %s", ("active", product_id))

    return True, None


@app.get("/health")
def health():
    return jsonify({"service": "inventory", "status": "ok"})


@app.get("/inventory/low-stock")
def low_stock():
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            SELECT id, name, category, stock, low_stock_threshold
            FROM products
            WHERE stock <= low_stock_threshold AND status = 'active'
            ORDER BY stock ASC
            """
        )
        return jsonify({"success": True, "products": cursor.fetchall()})
    finally:
        cursor.close()
        conn.close()


@app.get("/inventory/logs")
def inventory_logs():
    limit = int(request.args.get("limit", 200))
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            SELECT il.*, p.name AS product_name
            FROM inventory_log il
            LEFT JOIN products p ON il.product_id = p.id
            ORDER BY il.created_at DESC
            LIMIT %s
            """,
            (limit,),
        )
        return jsonify({"success": True, "logs": cursor.fetchall()})
    finally:
        cursor.close()
        conn.close()


@app.post("/inventory/validate-items")
def validate_items():
    payload = request.get_json() or {}
    items = payload.get("items") or []
    if not items:
        return jsonify({"success": False, "error": "items required"}), 400

    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        details = []
        for item in items:
            product_id = int(item.get("product_id"))
            quantity = int(item.get("quantity", 1))
            cursor.execute("SELECT id, name, stock, status FROM products WHERE id = %s", (product_id,))
            row = cursor.fetchone()
            if not row or row["status"] != "active" or row["stock"] < quantity:
                return jsonify({"success": False, "error": f"Product {product_id} unavailable"}), 400
            details.append({"product_id": product_id, "quantity": quantity, "stock": row["stock"]})
        return jsonify({"success": True, "items": details})
    finally:
        cursor.close()
        conn.close()


@app.post("/inventory/decrement-bulk")
def decrement_bulk():
    payload = request.get_json() or {}
    order_id = payload.get("order_id")
    order_number = payload.get("order_number", "")
    items = payload.get("items") or []
    if not order_id or not items:
        return jsonify({"success": False, "error": "order_id and items are required"}), 400

    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        for item in items:
            product_id = int(item.get("product_id"))
            quantity = int(item.get("quantity", 1))
            ok, err = _update_inventory(
                cursor,
                product_id,
                -quantity,
                "sale",
                reference_type="order",
                reference_id=order_id,
                notes=f"Order {order_number}",
            )
            if not ok:
                conn.rollback()
                return jsonify({"success": False, "error": err}), 400

            cursor.execute("UPDATE products SET purchases = purchases + %s WHERE id = %s", (quantity, product_id))

        conn.commit()
        return jsonify({"success": True})
    except Exception as exc:
        conn.rollback()
        return jsonify({"success": False, "error": str(exc)}), 500
    finally:
        cursor.close()
        conn.close()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=PORT, debug=True)
