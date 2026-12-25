# Mooni (FastAPI) for the VPS: see DEPLOY.md and docker-compose.prod.yml.
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# runtime dependencies only: the "# development" block of requirements.txt is left out
COPY requirements.txt .
RUN sed '/^# development/,$d' requirements.txt > /tmp/requirements.txt \
    && pip install -r /tmp/requirements.txt

COPY . .
RUN useradd --create-home --uid 10001 mooni \
    && mkdir -p media \
    && chown mooni media
USER mooni

EXPOSE 8000
# migrations first, then the app; the server's nginx terminates HTTPS and proxies here
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips='*'"]
