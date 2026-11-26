# Production Dockerfile for CardioAssist (Full-stack AI Cardiovascular Decision Support)
FROM python:3.11-slim

# Prevent Python from writing .pyc files and enable unbuffered output
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PORT=5005

WORKDIR /app

# Install system dependencies required for OpenCV, PyMuPDF, and EasyOCR
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libgl1 \
    libglib2.0-0 \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install python packages
COPY backend/requirements.txt ./backend/
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r ./backend/requirements.txt

# Pre-download and cache EasyOCR model weights during image build so startup is instant
COPY backend/setup_ocr.py ./backend/
RUN python backend/setup_ocr.py

# Copy application code
COPY backend ./backend/
COPY frontend ./frontend/

# Ensure uploads directory exists
RUN mkdir -p ./backend/uploads

EXPOSE 5005

# Run with Gunicorn WSGI server with generous timeout for ML inference
CMD ["sh", "-c", "gunicorn --workers 2 --bind 0.0.0.0:${PORT} --timeout 120 --chdir backend app:app"]
