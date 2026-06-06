FROM python:3.10-slim

# Create a non-root user
RUN useradd -m -U -u 1000 quantuser

WORKDIR /app

# Minimal layers
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy source code
COPY idx_alpha ./idx_alpha

# Setup data directory
RUN mkdir -p /data/sandbox && chown -R quantuser:quantuser /data

# Switch to non-root user
USER quantuser

ENV PYTHONPATH=/app
ENV IDX_DATA_BASE_PATH=/data

EXPOSE 8000
