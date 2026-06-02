FROM python:3.12-slim

# Install runtime dependencies (libpq for PostgreSQL) and build tools for any compiled packages
RUN apt-get update && \
    apt-get install -y --no-install-recommends gcc libpq-dev && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy source code and migration files
COPY src ./src
COPY alembic ./alembic
COPY alembic.ini .
COPY README.md .
COPY tests ./tests

# Clean up build tools – they are no longer needed after pip install
RUN apt-get purge -y --auto-remove gcc && \
    rm -rf /var/lib/apt/lists/*

# Expose FastAPI port
EXPOSE 8000

# Run migrations then start the server
CMD ["sh", "-c", "alembic upgrade head && uvicorn src.main:app --host 0.0.0.0 --port 8000"]
