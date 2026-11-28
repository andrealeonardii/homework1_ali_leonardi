FROM python:3.11-slim
WORKDIR /app
COPY services/market-data/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY common/ common/
COPY services/market-data/app/ app/
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8004"]
