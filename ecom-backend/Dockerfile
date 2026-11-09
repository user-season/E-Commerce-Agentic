FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv
COPY ecom-backend/pyproject.toml /srv/ecom-backend/pyproject.toml
COPY ecom-backend/app /srv/ecom-backend/app
COPY ecom-backend/alembic /srv/ecom-backend/alembic
COPY ecom-backend/scripts /srv/ecom-backend/scripts
COPY ecom-backend/alembic.ini /srv/ecom-backend/alembic.ini
COPY ecom-mlops /srv/ecom-mlops
WORKDIR /srv/ecom-mlops
RUN pip install --no-cache-dir .
WORKDIR /srv/ecom-backend
RUN pip install --no-cache-dir . && useradd -r -u 10001 appuser
USER appuser
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
