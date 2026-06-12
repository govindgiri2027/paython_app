FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt gunicorn
COPY . .
EXPOSE 5005
CMD ["gunicorn", "--bind", "0.0.0.0:5005", "app:app"]
