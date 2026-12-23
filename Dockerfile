# Use an official lightweight Python base image
FROM python:3.12-slim

# Prevent Python from writing .pyc files and disable output buffering for Docker logs
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_HOST=0.0.0.0 \
    APP_PORT=5000 \
    APP_DATA_DIR=/app/data \
    APP_ENV=production

# Set the working directory inside the container
WORKDIR /app

# Create a non-root user and group for safer container execution
RUN addgroup --system appgroup && adduser --system --ingroup appgroup appuser

# Install dependencies first to leverage Docker layer caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application source files with non-root ownership
COPY --chown=appuser:appgroup app/ ./app/

# Create the persistent data directory writable by the non-root user
RUN mkdir -p /app/data && chown appuser:appgroup /app/data

# Switch to the non-root user
USER appuser

# Document the port used by the Flask application
EXPOSE 5000

# Start the Flask web server
CMD ["python", "app/app.py"]
