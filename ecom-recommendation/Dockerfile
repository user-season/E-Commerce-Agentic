FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY pyproject.toml ./

RUN pip install --no-cache-dir . \
    && adduser --disabled-password --gecos "" app \
    && mkdir -p /app/artifacts \
    && chown app:app /app/artifacts

COPY app ./app
COPY worker.py ./worker.py

USER app

EXPOSE 8001

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001"]
