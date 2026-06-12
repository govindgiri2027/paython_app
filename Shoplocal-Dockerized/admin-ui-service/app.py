import os
import uuid
from datetime import datetime
from functools import wraps
from dotenv import load_dotenv
load_dotenv() 
import pymysql
import pymysql.cursors
import requests
from flask import Flask, flash, redirect, render_template, request, session, url_for, send_from_directory
from werkzeug.security import check_password_hash
from werkzeug.utils import secure_filename

API_GATEWAY_URL = os.environ.get("API_GATEWAY_URL", "http://127.0.0.1:9000")
STORE_FRONT_URL = os.environ.get("STORE_FRONT_URL", "http://127.0.0.1:8080")
PORT = int(os.environ.get("PORT", 5010))
TIMEOUT_SECONDS = int(os.environ.get("TIMEOUT_SECONDS", 8))

DB_HOST = os.environ.get("DB_HOST", "localhost")
DB_USER = os.environ.get("DB_USER", "root")
DB_PASSWORD = os.environ.get("DB_PASSWORD", "9022abid##")
DB_NAME = os.environ.get("DB_NAME", "shoplocal")
DB_PORT = int(os.environ.get("DB_PORT", 3306))

UPLOAD_FOLDER = os.environ.get("UPLOAD_FOLDER", "uploads")
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app = Flask(__name__, template_folder="templates")
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-key-change-in-production")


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


def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "admin_id" not in session:
            flash("Please login to access admin panel", "error")
            return redirect(url_for("admin_login"))
        return f(*args, **kwargs)

    return decorated


def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def save_uploaded_image(file_storage):
    if not file_storage or file_storage.filename == "":
        return None
    if not allowed_file(file_storage.filename):
        return None
    filename = secure_filename(file_storage.filename)
    name, ext = os.path.splitext(filename)
    unique = f"{name}_{uuid.uuid4().hex[:8]}{ext}"
    filepath = os.path.join(UPLOAD_FOLDER, unique)
    file_storage.save(filepath)
    return f"/uploads/{unique}"


def gateway_request(method: str, path: str, **kwargs):
    url = f"{API_GATEWAY_URL.rstrip('/')}{path}"
    try:
        resp = requests.request(method, url, timeout=TIMEOUT_SECONDS, **kwargs)
    except requests.RequestException:
        return None, 503

    try:
        return resp.json(), resp.status_code
    except Exception:
        return None, resp.status_code


def _to_dt(value):
    if isinstance(value, str):
        raw = value.replace("Z", "+00:00")
        for fmt in (None, "%a, %d %b %Y %H:%M:%S GMT"):
            try:
                return datetime.fromisoformat(raw) if fmt is None else datetime.strptime(value, fmt)
            except Exception:
                continue
    return value


def _normalize_dates(obj):
    if isinstance(obj, dict):
        out = {}
        for key, value in obj.items():
            if key.endswith("_at") and isinstance(value, str):
                out[key] = _to_dt(value)
            else:
                out[key] = _normalize_dates(value)
        return out
    if isinstance(obj, list):
        return [_normalize_dates(v) for v in obj]
    return obj


@app.template_filter("currency")
def currency_filter(value):
    try:
        return f"₹{float(value):,.2f}"
    except Exception:
        return f"₹{value}"


@app.route("/health")
def health():
    return {"service": "admin-ui", "status": "ok"}


@app.route("/uploads/<path:filename>")
def uploaded_file(filename):
    return send_from_directory(UPLOAD_FOLDER, filename)


@app.route("/")
def root():
    return redirect(url_for("admin_dashboard"))


@app.route("/home")
def home():
    return redirect(STORE_FRONT_URL)


@app.route("/product/<int:product_id>")
def product_detail(product_id):
    return redirect(f"{STORE_FRONT_URL.rstrip('/')}/product/{product_id}")


@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")
        conn = get_db_connection()
        cursor = conn.cursor()
        try:
            cursor.execute("SELECT * FROM admin_users WHERE username = %s AND is_active = TRUE", (username,))
            admin = cursor.fetchone()
            if admin and check_password_hash(admin.get("password_hash", ""), password):
                session["admin_id"] = admin["id"]
                session["admin_username"] = admin["username"]
                session["admin_role"] = admin.get("role")
                flash("Login successful!", "success")
                return redirect(url_for("admin_dashboard"))
            flash("Invalid username or password", "error")
        finally:
            cursor.close()
            conn.close()
    return render_template("admin/login.html")


@app.route("/admin/logout")
def admin_logout():
    session.clear()
    flash("Logged out successfully", "success")
    return redirect(url_for("admin_login"))


@app.route("/admin")
@admin_required
def admin_dashboard():
    products_res, _ = gateway_request("GET", "/api/catalog/products?include_inactive=1")
    orders_res, _ = gateway_request("GET", "/api/orders?limit=200")
    low_res, _ = gateway_request("GET", "/api/inventory/inventory/low-stock")

    products = _normalize_dates((products_res or {}).get("products", []))
    orders = _normalize_dates((orders_res or {}).get("orders", []))
    low_stock_products = _normalize_dates((low_res or {}).get("products", []))

    total_revenue = float(sum(float(o.get("total_amount", 0) or 0) for o in orders if o.get("payment_status") == "paid"))
    stats = {
        "total_products": len(products),
        "low_stock_count": len(low_stock_products),
        "total_orders": len(orders),
        "total_revenue": total_revenue,
    }
    return render_template("admin/dashboard.html", stats=stats, recent_orders=orders[:10], low_stock_products=low_stock_products[:10])


@app.route("/admin/orders")
@admin_required
def admin_orders():
    res, code = gateway_request("GET", "/api/orders?limit=500")
    if code != 200 or not res or not res.get("success"):
        flash("Failed to load orders", "error")
        return render_template("admin/orders.html", orders=[])
    return render_template("admin/orders.html", orders=_normalize_dates(res.get("orders", [])))


@app.route("/admin/orders/<int:order_id>")
@admin_required
def admin_order_detail(order_id):
    res, code = gateway_request("GET", f"/api/orders/{order_id}")
    if code != 200 or not res or not res.get("success"):
        flash("Order not found", "error")
        return redirect(url_for("admin_orders"))
    return render_template("admin/order_detail.html", order=_normalize_dates(res.get("order", {})), items=_normalize_dates(res.get("items", [])))


@app.route("/admin/inventory")
@admin_required
def admin_inventory():
    res, code = gateway_request("GET", "/api/inventory/inventory/logs?limit=200")
    logs = _normalize_dates((res or {}).get("logs", [])) if code == 200 else []
    for log in logs:
        log.setdefault("admin_username", None)
    return render_template("admin/inventory.html", logs=logs)


@app.route("/admin/inventory/analytics")
@admin_required
def admin_inventory_analytics():
    return render_template("admin/inventory_analytics.html", inventory_health=[], alerts=[], sales_velocity=[], forecasts=[])


@app.route("/admin/products")
@admin_required
def admin_products():
    res, code = gateway_request("GET", "/api/catalog/products?include_inactive=1")
    products = _normalize_dates((res or {}).get("products", [])) if code == 200 else []
    return render_template("admin/products.html", products=products)


@app.route("/admin/products/add", methods=["GET", "POST"])
@admin_required
def admin_add_product():
    if request.method == "POST":
        image_url = save_uploaded_image(request.files.get("image"))
        payload = {
            "name": request.form.get("name"),
            "description": request.form.get("description", ""),
            "price": request.form.get("price", "0"),
            "category": request.form.get("category", ""),
            "stock": request.form.get("stock", 0),
            "low_stock_threshold": request.form.get("low_stock_threshold", 5),
            "status": request.form.get("status", "active"),
            "image_url": image_url,
        }
        res, code = gateway_request("POST", "/api/catalog/products", json=payload)
        if code == 200 and res and res.get("success"):
            flash("Product added successfully", "success")
            return redirect(url_for("admin_products"))
        flash((res or {}).get("error", "Failed to add product"), "error")
    return render_template("admin/product_form.html", product=None)


@app.route("/admin/products/edit/<int:product_id>", methods=["GET", "POST"])
@admin_required
def admin_edit_product(product_id):
    product_res, product_code = gateway_request("GET", f"/api/catalog/products/{product_id}")
    if product_code != 200 or not product_res or not product_res.get("success"):
        flash("Product not found", "error")
        return redirect(url_for("admin_products"))

    product = _normalize_dates(product_res.get("product", {}))
    if request.method == "POST":
        image_url = product.get("image_url")
        image = request.files.get("image")
        if image and image.filename:
            uploaded = save_uploaded_image(image)
            if uploaded:
                image_url = uploaded

        payload = {
            "name": request.form.get("name", product.get("name")),
            "description": request.form.get("description", product.get("description", "")),
            "price": request.form.get("price", product.get("price", 0)),
            "category": request.form.get("category", product.get("category", "")),
            "stock": request.form.get("stock", product.get("stock", 0)),
            "low_stock_threshold": request.form.get("low_stock_threshold", product.get("low_stock_threshold", 5)),
            "status": request.form.get("status", product.get("status", "active")),
            "image_url": image_url,
        }
        res, code = gateway_request("PUT", f"/api/catalog/products/{product_id}", json=payload)
        if code == 200 and res and res.get("success"):
            flash("Product updated successfully", "success")
            return redirect(url_for("admin_products"))
        flash((res or {}).get("error", "Failed to update product"), "error")

    return render_template("admin/product_form.html", product=product)


@app.route("/admin/products/delete/<int:product_id>", methods=["POST"])
@admin_required
def admin_delete_product(product_id):
    res, code = gateway_request("DELETE", f"/api/catalog/products/{product_id}")
    if code == 200 and res and res.get("success"):
        flash("Product marked inactive", "success")
    else:
        flash((res or {}).get("error", "Failed to delete product"), "error")
    return redirect(url_for("admin_products"))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=PORT, debug=True)
