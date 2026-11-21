FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential libc6-dev libpq-dev \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /srv
COPY ecom-backend/pyproject.toml /srv/ecom-backend/pyproject.toml
COPY ecom-backend/app /srv/ecom-backend/app
COPY ecom-backend/alembic /srv/ecom-backend/alembic
COPY ecom-backend/scripts /srv/ecom-backend/scripts
COPY ecom-backend/alembic.ini /srv/ecom-backend/alembic.ini
COPY ecom-recommendation /srv/ecom-recommendation
WORKDIR /srv/ecom-recommendation
RUN pip install --no-cache-dir .
WORKDIR /srv/ecom-backend
RUN pip install --no-cache-dir . \
    && useradd -r -u 10001 appuser \
    && mkdir -p /var/lib/ecom/datasets \
    && chown -R appuser:appuser /var/lib/ecom
USER appuser
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
