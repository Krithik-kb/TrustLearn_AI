# Production Dockerfile for TrustLearn MVP Backend API
FROM python:3.11-slim

# Prevent Python from writing .pyc files and enable unbuffered logging
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8000 \
    HOST=0.0.0.0 \
    DATASETS_DIR=/app/datasets \
    TRUSTLEARN_DB_PATH=/app/data/trustlearn.db

# Set container working directory
WORKDIR /app

# Install lightweight runtime dependencies (curl for healthcheck)
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Create dedicated non-root user and persistent data directory
RUN groupadd --system trustlearn \
    && useradd --system --gid trustlearn --create-home --home-dir /home/trustlearn trustlearn \
    && mkdir -p /app/data \
    && chown -R trustlearn:trustlearn /app

# Copy dependency manifest first to leverage Docker layer caching
COPY requirements.txt .

# Install Python packages
RUN pip install --no-cache-dir -r requirements.txt

# Copy backend service code and runtime datasets with non-root ownership
COPY --chown=trustlearn:trustlearn backend /app/backend
COPY --chown=trustlearn:trustlearn datasets /app/datasets
COPY --chown=trustlearn:trustlearn scripts /app/scripts

# Run as dedicated non-root user
USER trustlearn

# Expose production runtime port
EXPOSE 8000

# Healthcheck endpoint monitoring
HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8000/api/v1/health || curl -f http://localhost:8000/health || exit 1

# Launch FastAPI backend with single uvicorn worker (SQLite single-writer safe)
CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
