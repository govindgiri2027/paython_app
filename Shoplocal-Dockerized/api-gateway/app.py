from urllib.parse import urljoin
import os

import requests
from flask import Flask, Response, jsonify, request

app = Flask(__name__)

PORT = int(os.environ.get("PORT", 9000))
TIMEOUT_SECONDS = int(os.environ.get("TIMEOUT_SECONDS", 10))
CATALOG_SERVICE_URL = os.environ.get("CATALOG_SERVICE_URL", "http://127.0.0.1:5001")
ORDER_SERVICE_URL = os.environ.get("ORDER_SERVICE_URL", "http://127.0.0.1:5002")
INVENTORY_SERVICE_URL = os.environ.get("INVENTORY_SERVICE_URL", "http://127.0.0.1:5003")
RECOMMENDATION_SERVICE_URL = os.environ.get("RECOMMENDATION_SERVICE_URL", "http://127.0.0.1:5004")
ADMIN_SERVICE_URL = os.environ.get("ADMIN_SERVICE_URL", "http://127.0.0.1:5005")
ADMIN_UI_SERVICE_URL = os.environ.get("ADMIN_UI_SERVICE_URL", "http://127.0.0.1:5010")

ROUTES = {
    "catalog": CATALOG_SERVICE_URL,
    "orders": ORDER_SERVICE_URL,
    "inventory": INVENTORY_SERVICE_URL,
    "recommendations": RECOMMENDATION_SERVICE_URL,
    "admin": ADMIN_SERVICE_URL,
    "admin-ui": ADMIN_UI_SERVICE_URL,
}


@app.get("/health")
def health():
    return jsonify({"service": "api-gateway", "status": "ok", "routes": ROUTES})


@app.get("/health/services")
def health_services():
    services = {}
    overall_ok = True

    for name, base_url in ROUTES.items():
        target = f"{base_url.rstrip('/')}/health"
        try:
            resp = requests.get(target, timeout=TIMEOUT_SECONDS)
            ok = resp.status_code == 200
            overall_ok = overall_ok and ok
            body = resp.json() if "application/json" in resp.headers.get("Content-Type", "") else {"raw": resp.text[:200]}
            services[name] = {
                "url": target,
                "status": "ok" if ok else "error",
                "http_status": resp.status_code,
                "response": body,
            }
        except requests.RequestException as exc:
            overall_ok = False
            services[name] = {"url": target, "status": "down", "error": str(exc)}

    return jsonify({"service": "api-gateway", "status": "ok" if overall_ok else "degraded", "services": services}), (200 if overall_ok else 503)


def _proxy(service_key: str, subpath: str):
    target_base = ROUTES.get(service_key)
    if not target_base:
        return jsonify({"success": False, "error": "Unknown service"}), 404

    target_url = urljoin(f"{target_base.rstrip('/')}/", subpath)
    incoming_headers = {k: v for k, v in request.headers if k.lower() not in {"host", "content-length"}}
    incoming_headers["X-Forwarded-By"] = "api-gateway"

    resp = requests.request(
        method=request.method,
        url=target_url,
        headers=incoming_headers,
        params=request.args,
        data=request.get_data(),
        cookies=request.cookies,
        allow_redirects=False,
        timeout=TIMEOUT_SECONDS,
    )

    excluded = {"content-encoding", "content-length", "transfer-encoding", "connection"}
    response_headers = [(k, v) for (k, v) in resp.raw.headers.items() if k.lower() not in excluded]
    return Response(resp.content, resp.status_code, response_headers)


@app.route("/api/<service_key>", methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"])
@app.route("/api/<service_key>/<path:subpath>", methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"])
def api_proxy(service_key: str, subpath: str = ""):
    return _proxy(service_key, subpath)


@app.route("/admin", methods=["GET", "POST"])
@app.route("/admin/<path:subpath>", methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"])
def admin_ui_proxy(subpath: str = ""):
    target = f"{ADMIN_UI_SERVICE_URL.rstrip('/')}/admin/{subpath}".rstrip("/")
    incoming_headers = {k: v for k, v in request.headers if k.lower() not in {"host", "content-length"}}
    incoming_headers["X-Forwarded-By"] = "api-gateway"

    resp = requests.request(
        method=request.method,
        url=target,
        headers=incoming_headers,
        params=request.args,
        data=request.get_data(),
        cookies=request.cookies,
        allow_redirects=False,
        timeout=TIMEOUT_SECONDS,
    )

    excluded = {"content-encoding", "content-length", "transfer-encoding", "connection"}
    response_headers = [(k, v) for (k, v) in resp.raw.headers.items() if k.lower() not in excluded]
    return Response(resp.content, resp.status_code, response_headers)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=PORT, debug=True)
