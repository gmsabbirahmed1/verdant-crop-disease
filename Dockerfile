# Verdant: Django API + static frontend in one container.
# Built for Hugging Face Spaces (Docker SDK), which routes traffic to port 7860,
# but works on any container host.
FROM python:3.12-slim

# libgl/libglib are needed by OpenCV, which Ultralytics uses for image I/O.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# Spaces runs containers as UID 1000.
RUN useradd --create-home --uid 1000 app
WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    YOLO_CONFIG_DIR=/tmp/Ultralytics \
    DJANGO_DEBUG=0 \
    DJANGO_ALLOWED_HOSTS=.hf.space,localhost,127.0.0.1 \
    PORT=7860

# CPU-only torch keeps the image ~2 GB smaller than the default CUDA build.
COPY backend/requirements.txt backend/requirements.txt
RUN pip install torch==2.13.0 torchvision==0.28.0 --index-url https://download.pytorch.org/whl/cpu \
    && pip install -r backend/requirements.txt gunicorn

COPY --chown=app:app backend/ backend/
COPY --chown=app:app frontend/ frontend/

USER app
WORKDIR /app/backend
EXPOSE 7860

# One worker keeps a single copy of the model in memory; threads handle
# concurrent requests. If no DJANGO_SECRET_KEY secret is configured, a random
# one is generated per start (the app keeps no sessions or user data).
CMD ["sh", "-c", "export DJANGO_SECRET_KEY=\"${DJANGO_SECRET_KEY:-$(python -c 'import secrets; print(secrets.token_urlsafe(50))')}\"; exec gunicorn backend.wsgi:application --bind 0.0.0.0:${PORT} --workers 1 --threads 4 --timeout 120"]
