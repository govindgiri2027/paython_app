# recommendation-service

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
- `GET /recommendations/<product_id>`
- `GET /trending`
