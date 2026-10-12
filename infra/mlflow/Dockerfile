FROM python:3.11-slim-bookworm
WORKDIR /app
COPY infra/mlflow/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt && useradd --uid 10001 --create-home mlflow
COPY shared /app/shared
COPY infra/mlflow /app/infra/mlflow
USER 10001:10001
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
CMD ["python", "-m", "infra.mlflow.server"]
