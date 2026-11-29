# Build context is the repo root (see docker-compose.yml) so the demo/ folder can be included.
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends libsndfile1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY services/api/requirements*.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# Speaker verification (SpeechBrain on the CPU). Tested: installs cleanly, adds about 2 minutes to the build
# and about 1.5 GB to the image; the model itself downloads at startup in the background. If these packages
# ever fail to install, the build still succeeds and the API uses language routing (/health says "fallback").
# For a lean build without it:  docker compose build --build-arg INSTALL_SPEAKER=0 api
ARG INSTALL_SPEAKER=1
RUN if [ "$INSTALL_SPEAKER" = "1" ]; then \
      pip install --no-cache-dir -r requirements-speaker.txt \
      || echo "WARNING: the speaker packages did not install; the API will use language routing"; \
    fi
# Model downloads land under /app/.cache (a volume in docker-compose.yml) so a restart does not download again.
ENV HF_HOME=/app/.cache/hf HF_HUB_DISABLE_TELEMETRY=1
# Some hosts (Hugging Face Spaces, Render, Railway) run the container as a non-root user (for example uid 1000).
# Make the app and cache folders writable by anyone so the speaker model can still download there. Running as root
# (docker compose) is unaffected.
RUN mkdir -p /app/.cache/hf && chmod -R a+rwX /app

COPY services/api/app ./app
COPY demo /demo
ENV DEMO_DIR=/demo

# Hosts tell the app which port to use through PORT (Render, Railway, Cloud Run); locally it is 8000.
ENV PORT=8000
EXPOSE 8000
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT}"]
