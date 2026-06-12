# catalog-service

## Run
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
set -a; source .env; set +a
python app.py
```

## Endpoints
- `GET /health`
- `GET /categories`
- `GET /products`
- `GET /products/<id>`
- `POST /products`
- `PUT /products/<id>`
- `DELETE /products/<id>`
