from decimal import Decimal
from datetime import datetime
import uuid
import os
from dotenv import load_dotenv
load_dotenv()
import requests
from flask import Flask, jsonify, request
import pymysql
import pymysql.cursors

app = Flask(__name__)

DB_HOST = os.environ.get("DB_HOST", "localhost")
DB_USER = os.environ.get("DB_USER", "root")
DB_PASSWORD = os.environ.get("DB_PASSWORD", "p@ssw0rd")
DB_NAME = os.environ.get("DB_NAME", "shoplocal")
DB_PORT = int(os.environ.get("DB_PORT", 3306))
PORT = int(os.environ.get("PORT", 5002))

CATALOG_SERVICE_URL = os.environ.get("CATALOG_SERVICE_URL", "http://127.0.0.1:5001")
INVENTORY_SERVICE_URL = os.environ.get("INVENTORY_SERVICE_URL", "http://127.0.0.1:5003")

TIMEOUT_SECONDS = int(os.environ.get("TIMEOUT_SECONDS", 5))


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


def generate_order_number() -> str:
    timestamp = datetime.utcnow().strftime("%Y%m%d%H%M%S")
    random_str = str(uuid.uuid4())[:6].upper()
    return f"SL-{timestamp}-{random_str}"


def _fetch_product(product_id: int):
    resp = requests.get(
        f"{CATALOG_SERVICE_URL}/products/{product_id}",
        timeout=TIMEOUT_SECONDS,
    )

    if resp.status_code != 200:
        return None

    data = resp.json()
    return data.get("product") if data.get("success") else None


@app.get("/health")
def health():
    return jsonify({"service": "order", "status": "ok"})


@app.get("/")
def list_orders():
    limit = int(request.args.get("limit", 50))

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        cursor.execute(
            "SELECT * FROM orders ORDER BY created_at DESC LIMIT %s",
            (limit,),
        )

        rows = cursor.fetchall()

        for row in rows:
            row["total_amount"] = float(row["total_amount"] or 0)

        return jsonify({"success": True, "orders": rows})

    finally:
        cursor.close()
        conn.close()


@app.get("/<int:order_id>")
def get_order(order_id: int):

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        cursor.execute("SELECT * FROM orders WHERE id = %s", (order_id,))
        order = cursor.fetchone()

        if not order:
            return jsonify({"success": False, "error": "Order not found"}), 404

        cursor.execute(
            "SELECT * FROM order_items WHERE order_id = %s",
            (order_id,),
        )

        items = cursor.fetchall()

        order["total_amount"] = float(order["total_amount"])

        for item in items:
            item["price"] = float(item["price"])
            item["subtotal"] = float(item["subtotal"])

        return jsonify({
            "success": True,
            "order": order,
            "items": items
        })

    finally:
        cursor.close()
        conn.close()


@app.post("/")
def create_order():

    data = request.get_json() or {}

    items = data.get("items") or []
    customer_name = data.get("customer_name")
    customer_email = data.get("customer_email")
    customer_phone = data.get("customer_phone")
    shipping_address = data.get("shipping_address", "")

    if not items:
        return jsonify({"success": False, "error": "No items in order"}), 400

    # validate inventory
    validate_resp = requests.post(
        f"{INVENTORY_SERVICE_URL}/inventory/validate-items",
        json={"items": items},
        timeout=TIMEOUT_SECONDS,
    )

    if validate_resp.status_code != 200:
        return jsonify({
            "success": False,
            "error": "Inventory validation failed"
        }), 400

    try:
        validation_data = validate_resp.json()
    except Exception:
        return jsonify({
            "success": False,
            "error": "Inventory service returned invalid data"
        }), 500

    if not validation_data.get("success", True):
        return jsonify(validation_data), 400

    order_items = []
    total = Decimal("0.00")

    for it in items:

        product_id = int(it.get("product_id"))
        quantity = int(it.get("quantity", 1))

        product = _fetch_product(product_id)

        if not product:
            return jsonify({
                "success": False,
                "error": f"Product {product_id} not found"
            }), 400

        price = Decimal(str(product["price"]))
        subtotal = price * quantity

        total += subtotal

        order_items.append({
            "product_id": product_id,
            "product_name": product["name"],
            "quantity": quantity,
            "price": price,
            "subtotal": subtotal,
        })

    conn = get_db_connection()
    cursor = conn.cursor()

    try:

        order_number = generate_order_number()

        cursor.execute(
            """
            INSERT INTO orders
            (order_number, customer_name, customer_email, customer_phone,
             total_amount, status, payment_status, shipping_address, created_at)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,NOW())
            """,
            (
                order_number,
                customer_name,
                customer_email,
                customer_phone,
                total,
                "confirmed",
                "paid",
                shipping_address,
            ),
        )

        order_id = cursor.lastrowid

        for item in order_items:

            cursor.execute(
                """
                INSERT INTO order_items
                (order_id, product_id, product_name, quantity,
                 price, subtotal, created_at)
                VALUES (%s,%s,%s,%s,%s,%s,NOW())
                """,
                (
                    order_id,
                    item["product_id"],
                    item["product_name"],
                    item["quantity"],
                    item["price"],
                    item["subtotal"],
                ),
            )

        conn.commit()

    except Exception as exc:

        conn.rollback()

        return jsonify({
            "success": False,
            "error": str(exc)
        }), 500

    finally:
        cursor.close()
        conn.close()

    stock_resp = requests.post(
        f"{INVENTORY_SERVICE_URL}/inventory/decrement-bulk",
        json={
            "order_id": order_id,
            "order_number": order_number,
            "items": items,
        },
        timeout=TIMEOUT_SECONDS,
    )

    if stock_resp.status_code != 200:

        conn = get_db_connection()
        cursor = conn.cursor()

        try:

            cursor.execute(
                "UPDATE orders SET status=%s, payment_status=%s WHERE id=%s",
                ("cancelled", "failed", order_id),
            )

            conn.commit()

        finally:
            cursor.close()
            conn.close()

        return jsonify({
            "success": False,
            "error": "Inventory update failed; order cancelled"
        }), 409

    return jsonify({
        "success": True,
        "order_id": order_id,
        "order_number": order_number,
        "total": str(total),
    })


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=PORT, debug=True)
