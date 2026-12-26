FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

# Reads receipts. Add tesseract-ocr-<language> packages for other languages.
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
# The key is only needed to load the settings and is not kept
RUN SECRET_KEY=build python manage.py collectstatic --noinput \
    && useradd --system --uid 10001 app \
    && mkdir -p /data/media && chown -R app /data
USER app
ENV MEDIA_ROOT=/data/media

EXPOSE 8000
# The log format leaves out query strings, which can hold search text and amounts
CMD ["gunicorn", "hubSettings.wsgi", "--bind", "0.0.0.0:8000", "--workers", "3", "--threads", "4", \
     "--worker-tmp-dir", "/dev/shm", "--access-logfile", "-", "--access-logformat", "%(m)s %(U)s %(s)s %(L)ss"]
