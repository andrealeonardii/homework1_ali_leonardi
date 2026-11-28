FROM python:3.11-slim
WORKDIR /app
COPY services/portfolio/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY common/ common/
COPY contracts/ contracts/
RUN python -m grpc_tools.protoc -I contracts --python_out=. --grpc_python_out=. contracts/portfolio.proto
COPY services/portfolio/app/ app/
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8002"]
