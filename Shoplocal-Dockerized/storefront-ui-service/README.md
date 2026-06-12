# storefront-ui-service

Customer-facing UI service (main storefront) separated from monolith.

## Run
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
set -a; source .env; set +a
python app.py
```

## URL
- Storefront: `http://127.0.0.1:8080/`

## Depends On
- API Gateway (`http://127.0.0.1:9000` by default)

## Routes
- `GET /health`
- `GET /`
- `GET /product/<id>`
- `GET /cart`
- `POST /add-to-cart/<id>`
- `POST /update-cart/<id>`
- `GET /remove-from-cart/<id>`
- `GET /checkout`
- `POST /place-order`
- `GET /order/<id>`
- `GET /about`
