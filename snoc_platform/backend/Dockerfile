# Slim Python 3.12 image as the runtime base
FROM python:3.12-slim

WORKDIR /app

# Install dependencies
COPY snoc_platform/backend/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# Copy all source code
COPY snoc_platform/ /app/snoc_platform/
COPY workflow/ /app/workflow/

# Add backend directory to Python path so imports like 'from database' work
ENV PYTHONPATH=/app/snoc_platform/backend:/app

# Port 8080 is the SNOC backend's documented port (see README / docker-compose)
EXPOSE 8080

# Run uvicorn against main:app (module-level import of the FastAPI app)
CMD ["python", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080"]