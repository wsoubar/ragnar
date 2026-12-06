FROM node:22-bookworm-slim AS frontend
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    RAGNAR_CONFIG=/app/data/config.yaml RAGNAR_INDEX=/app/data/index \
    RAGNAR_EVALUATION=/app/data/evaluation.sqlite3 RAGNAR_REQUIRE_API_KEY=1 \
    RAGNAR_FRONTEND_DIST=/app/frontend/dist
WORKDIR /app
COPY pyproject.toml ./
COPY src/ ./src/
RUN apt-get update && apt-get install -y --no-install-recommends poppler-utils \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir . && useradd --system --uid 10001 --create-home ragnar \
    && mkdir -p /app/data /app/documents && chown -R ragnar:ragnar /app/data
COPY --from=frontend /build/dist ./frontend/dist
USER ragnar
EXPOSE 8000
CMD ["uvicorn", "ragnar.api:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
