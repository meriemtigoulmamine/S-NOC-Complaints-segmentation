# Slim Python 3.12 base image keeps the container small.
FROM python:3.12-slim

# All COPY/CMD paths below are relative to this working directory.
WORKDIR /app

# Install dependencies
# Installed before copying source so image layers cache well.
COPY ingestion/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy ingestion module
# The package is imported as `ingestion.*` from /app.
COPY ingestion/ ./ingestion/

# Default: run both listener and API
# Mode "both" starts the IMAP listener thread and the REST API in one process.
CMD ["python", "-m", "ingestion.main", "--mode", "both"]
