# syntax=docker/dockerfile:1
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8888 \
    DB_PATH=/app/data/mall.db \
    LOG_LEVEL=INFO

WORKDIR /app

# Create non-root user
RUN groupadd --system app && useradd --system --gid app --home-dir /app app

# Install dependencies first for better layer caching
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Prepare writable data directory
RUN mkdir -p /app/data && chown -R app:app /app

USER app

EXPOSE 8888

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8888/health')" || exit 1

CMD ["python", "app.py"]