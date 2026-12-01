FROM mcr.microsoft.com/playwright/python:v1.47.0-jammy
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY worker/requirements.txt .
RUN pip install -r requirements.txt
COPY backend/models ./models
COPY worker/ .
CMD ["celery", "-A", "celery_app", "worker", "-Q", "scraping", "-l", "INFO", "--concurrency", "2"]