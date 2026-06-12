FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt gunicorn
COPY . .
EXPOSE 9000
CMD ["gunicorn", "--bind", "0.0.0.0:9000", "app:app"]
