# Playwright's image ships Chromium + all system deps
FROM mcr.microsoft.com/playwright/python:v1.48.0-jammy

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    SCRAPESTACK_OUTPUT=/app/data/output

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY scrapestack ./scrapestack
COPY tests ./tests

EXPOSE 8000
# default: start the API over whatever is in the data volume
CMD ["uvicorn", "scrapestack.api:app", "--host", "0.0.0.0", "--port", "8000"]
