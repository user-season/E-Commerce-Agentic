FROM python:3.11-slim-bookworm
WORKDIR /app
COPY requirements-ml.txt ./
COPY model_service/requirements.txt ./model_service/requirements.txt
COPY mlops/requirements.txt ./mlops/requirements.txt
RUN pip install --no-cache-dir -r mlops/requirements.txt && useradd --uid 10001 --create-home trainer
COPY mlops ./mlops
COPY model_service ./model_service
COPY shared ./shared
USER 10001:10001
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 BENTOML_DO_NOT_TRACK=True OMP_NUM_THREADS=1
CMD ["python", "-m", "mlops.train_model"]
