# Development/bootstrap image. Production uses the immutable generated release image.
FROM python:3.11-slim-bookworm
WORKDIR /app
COPY requirements-ml.txt ./
COPY model_service/requirements.txt ./model_service/requirements.txt
RUN pip install --no-cache-dir -r model_service/requirements.txt && useradd --uid 10001 --create-home bento
COPY model_service ./model_service
COPY shared ./shared
USER 10001:10001
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 BENTOML_DO_NOT_TRACK=True
CMD ["bentoml", "serve", "model_service.service:PaymentRiskService", "--host", "0.0.0.0", "--port", "8000"]
