FROM python:3.13-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    KAVACH_HOST=0.0.0.0 \
    KAVACH_PORT=8780

RUN apt-get update && apt-get install -y --no-install-recommends \
      ca-certificates curl gnupg \
    && mkdir -p /etc/apt/keyrings \
    && curl -fsSL https://deb.nodesource.com/gpgkey/nodesource-repo.gpg.key \
       | gpg --dearmor -o /etc/apt/keyrings/nodesource.gpg \
    && echo "deb [signed-by=/etc/apt/keyrings/nodesource.gpg] https://deb.nodesource.com/node_22.x nodistro main" \
       > /etc/apt/sources.list.d/nodesource.list \
    && apt-get update && apt-get install -y --no-install-recommends nodejs \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt verified-versions.txt package.json package-lock.json ./
RUN pip install --no-cache-dir -r requirements.txt -c verified-versions.txt \
    && npm ci --no-audit --no-fund

COPY . .

RUN useradd --create-home --shell /usr/sbin/nologin kavach \
    && mkdir -p /app/data/staging/orders /app/data/public \
    && chown -R kavach:kavach /app/data

USER kavach
EXPOSE 8780

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8780/healthz', timeout=3)" || exit 1

CMD ["python", "-B", "server.py", "--host", "0.0.0.0", "--port", "8780", "--require-mfa", "--pilot-db", "/app/data/staging/pilot.sqlite3", "--source-dir", "/app/data/staging/orders"]
