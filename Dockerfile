# Verdant: Django API + static frontend in one container, running the ONNX
# model with onnxruntime (no torch), so the image stays small.
FROM python:3.12-slim

RUN useradd --create-home --uid 1000 app
WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    DJANGO_DEBUG=0 \
    DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1 \
    PORT=8000     MALLOC_ARENA_MAX=2

COPY backend/requirements.txt backend/requirements.txt
RUN pip install -r backend/requirements.txt

COPY --chown=app:app backend/ backend/
COPY --chown=app:app frontend/ frontend/

USER app
WORKDIR /app/backend
EXPOSE 8000

# Set DJANGO_SECRET_KEY and DJANGO_ALLOWED_HOSTS for your host. Without a key,
# a random one is generated per start (the app keeps no sessions or user data).
CMD ["sh", "-c", "export DJANGO_SECRET_KEY=\"${DJANGO_SECRET_KEY:-$(python -c 'import secrets; print(secrets.token_urlsafe(50))')}\"; exec gunicorn backend.wsgi:application --bind 0.0.0.0:${PORT} --workers 1 --threads 1 --timeout 120"]
