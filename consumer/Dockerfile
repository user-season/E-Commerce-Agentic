FROM python:3.11-slim

WORKDIR /app

# Install system dependencies required by confluent-kafka (C library + compiler)
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    build-essential \
    librdkafka-dev \
    && rm -rf /var/lib/apt/lists/*

COPY consumer/requirements.txt .

# Upgrade pip and add timeout/retry flags to survive network drops during parallel builds
RUN pip install --upgrade pip && \
    pip install --default-timeout=100 --retries=5 --no-cache-dir -r requirements.txt

COPY consumer .
COPY shared ./shared

CMD ["python", "consumer.py"]