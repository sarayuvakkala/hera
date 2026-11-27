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

# Speaker verification is optional. Without it the API falls back to language routing.
ARG INSTALL_SPEAKER=0
RUN if [ "$INSTALL_SPEAKER" = "1" ]; then pip install --no-cache-dir -r requirements-speaker.txt; fi

COPY services/api/app ./app
COPY demo /demo
ENV DEMO_DIR=/demo

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
