FROM node:22-alpine AS assets
WORKDIR /app
COPY WebFlask/package.json WebFlask/package-lock.json ./
RUN npm ci
COPY WebFlask/vite.config.js WebFlask/jsconfig.json ./
COPY WebFlask/resources ./resources
COPY WebFlask/public ./public
RUN npm run build

FROM python:3.12-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    MYVENTORY_SEED=true

RUN apt-get update \
    && apt-get install -y --no-install-recommends libpq5 curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY WebFlask/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY WebFlask/ ./
COPY --from=assets /app/static/dist ./static/dist
COPY ML/data/Transactions.csv ML/data/Stock.csv ML/data/ItemMaster.csv ./data/
COPY Docker/webflask/entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod +x /usr/local/bin/entrypoint.sh \
    && useradd --create-home --uid 10001 myventory \
    && chown -R myventory:myventory /app

USER myventory

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
    CMD curl -fsS http://127.0.0.1:8000/api/v1/health || exit 1

ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "3", "--timeout", "60", "--access-logfile", "-", "wsgi:app"]
