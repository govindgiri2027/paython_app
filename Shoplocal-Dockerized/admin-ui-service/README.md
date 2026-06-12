# admin-ui-service

## Run
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
set -a; source .env; set +a
python app.py
```

## URLs
- Login: `http://127.0.0.1:5010/admin/login`

## Endpoints
- `GET /health`
- `GET,POST /admin/login`
- `GET /admin/logout`
- `GET /admin`
- `GET /admin/orders`
- `GET /admin/orders/<id>`
- `GET /admin/inventory`
- `GET /admin/inventory/analytics`
- `GET /admin/products`
- `GET,POST /admin/products/add`
- `GET,POST /admin/products/edit/<id>`
- `POST /admin/products/delete/<id>`
