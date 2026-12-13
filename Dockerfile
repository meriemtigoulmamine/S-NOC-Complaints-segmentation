# Slim Python 3.12 base image keeps the container small.
FROM python:3.12-slim

# supervisord supervises the two long-running processes in this container.
RUN apt-get update && apt-get install -y --no-install-recommends \
    supervisor \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python dependencies first for better layer caching.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Application code: mock AD data, ingestion package, workflow package, and
# the supervisord configuration that drives the entrypoint.
COPY data/ ./data/
COPY ingestion/ ./ingestion/
COPY workflow/ ./workflow/
COPY supervisord.conf .

# Ingestion API port (uvicorn listens on 8000).
EXPOSE 8000

# Entrypoint: supervisord starts [program:ingestion] and [program:workflow].
CMD ["supervisord", "-c", "supervisord.conf"]
