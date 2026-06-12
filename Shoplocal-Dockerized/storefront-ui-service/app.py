from decimal import Decimal
from dotenv import load_dotenv

import os

import requests
from flask import Flask, flash, redirect, render_template, request, session, url_for

app = Flask(__name__, template_folder="templates", static_folder="static")
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-key-change-in-production")

API_GATEWAY_URL = os.environ.get("API_GATEWAY_URL", "http://127.0.0.1:9000")
API_GATEWAY_TIMEOUT = int(os.environ.get("API_GATEWAY_TIMEOUT", 8))
PORT = int(os.environ.get("PORT", 8080))


def gateway_request(method: str, path: str, **kwargs):
    url = f"{API_GATEWAY_URL.rstrip('/')}{path}"
    try:
        resp = requests.request(method, url, timeout=API_GATEWAY_TIMEOUT, **kwargs)
    except requests.RequestException:
        app.logger.exception("Gateway request failed: %s %s", method, url)
        return None, 503

    try:
        body = resp.json()
    except Exception:
        body = None
    return body, resp.status_code


@app.template_filter("currency")
def currency_filter(value):
    try:
        return f"₹{float(value):,.2f}"
    except Exception:
        return f"₹{value}"


@app.get("/health")
def health():
    return {"service": "storefront-ui", "status": "ok"}


@app.route("/")
def home():
    try:
        category = request.args.get("category")
        params = {"category": category} if category else None
        products_res, products_code = gateway_request("GET", "/api/catalog/products", params=params)
        categories_res, categories_code = gateway_request("GET", "/api/catalog/categories")

        if products_code != 200 or categories_code != 200 or not products_res or not categories_res:
            raise RuntimeError("Gateway returned error")

        products = products_res.get("products", [])
        categories = categories_res.get("categories", [])
        return render_template("home.html", products=products, categories=categories, current_category=category)
    except Exception:
        app.logger.exception("Error in home route")
        flash("Something went wrong loading products", "error")
        return render_template("home.html", products=[], categories=[], current_category=None)


@app.route("/product/<int:product_id>")
def product_detail(product_id):
    try:
        product_res, product_code = gateway_request("GET", f"/api/catalog/products/{product_id}")
        if product_code != 200 or not product_res or not product_res.get("success"):
            flash("Product not found", "error")
            return redirect(url_for("home"))
        product = product_res.get("product", {})

        recs_res, recs_code = gateway_request("GET", f"/api/recommendations/recommendations/{product_id}")
        recommendations = []
        if recs_code == 200 and recs_res and recs_res.get("success"):
            recommendations = recs_res.get("recommendations", [])

        return render_template("product.html", product=product, recommendations=recommendations)
    except Exception:
        app.logger.exception("Error in product detail route")
        flash("Unable to load product details right now", "error")
        return redirect(url_for("home"))


@app.route("/cart")
def view_cart():
    cart = session.get("cart", {})
    cart_items = []
    total = Decimal("0.00")

    if cart:
        products_res, products_code = gateway_request("GET", "/api/catalog/products")
        if products_code == 200 and products_res and products_res.get("success"):
            product_map = {str(p["id"]): p for p in products_res.get("products", [])}
            for product_id_str, quantity in cart.items():
                product = product_map.get(product_id_str)
                if product and product.get("status") == "active":
                    item_total = Decimal(str(product["price"])) * int(quantity)
                    cart_items.append({"product": product, "quantity": int(quantity), "item_total": item_total})
                    total += item_total
    return render_template("cart.html", cart_items=cart_items, total=total)


@app.route("/add-to-cart/<int:product_id>", methods=["POST"])
def add_to_cart(product_id):
    quantity = int(request.form.get("quantity", 1))
    product_res, product_code = gateway_request("GET", f"/api/catalog/products/{product_id}")
    product = product_res.get("product") if product_code == 200 and product_res else None

    if not product or product.get("status") != "active":
        flash("Product not found", "error")
        return redirect(url_for("home"))

    if product["stock"] < quantity:
        flash(f'Only {product["stock"]} items available', "error")
        return redirect(url_for("product_detail", product_id=product_id))

    cart = session.get("cart", {})
    pid_str = str(product_id)
    if pid_str in cart:
        new_qty = cart[pid_str] + quantity
        if product["stock"] < new_qty:
            flash(f'Cannot add more. Only {product["stock"]} items available', "error")
            return redirect(url_for("product_detail", product_id=product_id))
        cart[pid_str] = new_qty
    else:
        cart[pid_str] = quantity

    session["cart"] = cart
    flash(f'{product["name"]} added to cart!', "success")
    return redirect(url_for("view_cart"))


@app.route("/update-cart/<int:product_id>", methods=["POST"])
def update_cart(product_id):
    quantity = int(request.form.get("quantity", 1))
    cart = session.get("cart", {})
    pid_str = str(product_id)
    if quantity > 0:
        cart[pid_str] = quantity
    else:
        cart.pop(pid_str, None)
    session["cart"] = cart
    flash("Cart updated", "success")
    return redirect(url_for("view_cart"))


@app.route("/remove-from-cart/<int:product_id>")
def remove_from_cart(product_id):
    cart = session.get("cart", {})
    cart.pop(str(product_id), None)
    session["cart"] = cart
    flash("Item removed from cart", "success")
    return redirect(url_for("view_cart"))


@app.route("/checkout")
def checkout():
    cart = session.get("cart", {})
    if not cart:
        flash("Your cart is empty", "error")
        return redirect(url_for("home"))

    cart_items = []
    total = Decimal("0.00")
    products_res, products_code = gateway_request("GET", "/api/catalog/products")
    if products_code == 200 and products_res and products_res.get("success"):
        product_map = {str(p["id"]): p for p in products_res.get("products", [])}
        for product_id_str, quantity in cart.items():
            product = product_map.get(product_id_str)
            if product:
                item_total = Decimal(str(product["price"])) * int(quantity)
                cart_items.append({"product": product, "quantity": int(quantity), "item_total": item_total})
                total += item_total

    return render_template("checkout.html", cart_items=cart_items, total=total)


@app.route("/place-order", methods=["POST"])
def place_order():
    cart = session.get("cart", {})
    if not cart:
        flash("Your cart is empty", "error")
        return redirect(url_for("home"))

    customer_name = request.form.get("customer_name")
    customer_email = request.form.get("customer_email")
    customer_phone = request.form.get("customer_phone")
    shipping_address = request.form.get("shipping_address", "")

    if not all([customer_name, customer_email, customer_phone]):
        flash("Please fill all required fields", "error")
        return redirect(url_for("checkout"))

    items = []
    for product_id_str, qty in cart.items():
        try:
            items.append({
                "product_id": int(product_id_str),
                "quantity": int(qty)
            })
        except Exception:
            flash("Invalid product in cart", "error")
            return redirect(url_for("view_cart"))

    order_res, order_code = gateway_request(
        "POST",
        "/api/orders",
        json={
            "customer_name": customer_name,
            "customer_email": customer_email,
            "customer_phone": customer_phone,
            "shipping_address": shipping_address,
            "items": items,
        },
    )

    if order_code != 200 or not order_res or not order_res.get("success"):
        error_msg = (order_res or {}).get("error", "Unable to place order right now")
        flash(error_msg, "error")
        return redirect(url_for("view_cart"))

    # Extract order_id safely
    order_id = order_res.get("order_id")

    if not order_id:
        flash("Order created but order ID missing from service", "error")
        return redirect(url_for("home"))

    session.pop("cart", None)

    flash(f'Order {order_res.get("order_number", order_id)} placed successfully!', "success")

    return redirect(url_for("order_confirmation", order_id=order_id))

@app.route("/order/<int:order_id>")
def order_confirmation(order_id):
    order_res, order_code = gateway_request("GET", f"/api/orders/{order_id}")
    if order_code != 200 or not order_res or not order_res.get("success"):
        flash("Order not found", "error")
        return redirect(url_for("home"))

    return render_template(
        "order_confirmation.html",
        order=order_res.get("order"),
        order_items=order_res.get("items", []),
    )


@app.route("/about")
def about():
    return render_template("about.html")


@app.errorhandler(404)
def not_found(_):
    return render_template("404.html"), 404


@app.errorhandler(500)
def server_error(_):
    return render_template("500.html"), 500

if __name__ == '__main__':
    # Get PORT from env, fallback to 8080 if not found
    port = int(os.environ.get("PORT", 8080))
    app.run(host='0.0.0.0', port=port, debug=True)
