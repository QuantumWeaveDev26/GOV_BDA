#!/usr/bin/env bash
# Deploy KAVACH (BDA Court Compliance Monitor) on an Ubuntu 24.04 VM in India
# (AWS Mumbai ap-south-1, Azure Central India, or GCP Mumbai asia-south1)
# with Nginx TLS + Let's Encrypt + 45 real disposed BDA orders pre-ingested.
set -euo pipefail

cd "$(dirname "$0")/.."

if [[ ! -f deploy/.env ]]; then
  echo "Create deploy/.env from deploy/.env.example (set KAVACH_DOMAIN, LETSENCRYPT_EMAIL, and SMTP credentials)."
  exit 1
fi
if [[ ! -f deploy/contacts.json ]]; then
  cp deploy/contacts.example.json deploy/contacts.json
  echo "Copied deploy/contacts.example.json -> deploy/contacts.json (update recipient emails for live SMTP alerts)."
fi

set -a
source deploy/.env
set +a

: "${KAVACH_DOMAIN:?Set KAVACH_DOMAIN in deploy/.env}"
: "${LETSENCRYPT_EMAIL:?Set LETSENCRYPT_EMAIL in deploy/.env}"

if ! command -v docker >/dev/null 2>&1; then
  curl -fsSL https://get.docker.com | sh
fi

echo "==> Building KAVACH container image..."
docker compose build kavach

echo "==> Provisioning authenticated pilot staff accounts & TOTP MFA (interactive)..."
docker compose run --rm -it kavach python -B pilot_access.py --db /app/data/staging/pilot.sqlite3 setup-roles

echo "==> Staging 2025 Bengaluru HC BDA orders as PENDING for Legal Cell review (not auto-approved)..."
docker compose run --rm kavach python -B ingest_bda_archive.py --year 2025 --limit 45 --db /app/data/staging/pilot.sqlite3 --source-dir /app/data/staging/orders

echo "==> Issuing Let's Encrypt TLS certificate for ${KAVACH_DOMAIN}..."
docker run --rm -p 80:80 \
  -v "$(basename "$PWD")_certbot_conf:/etc/letsencrypt" \
  -v "$(basename "$PWD")_certbot_www:/var/www/certbot" \
  certbot/certbot certonly --standalone \
  --non-interactive --agree-tos --email "${LETSENCRYPT_EMAIL}" \
  -d "${KAVACH_DOMAIN}"

echo "==> Starting KAVACH behind HTTPS Nginx + Certbot auto-renewal..."
docker compose up -d

echo ""
echo "KAVACH is live at: https://${KAVACH_DOMAIN}/oversight"
echo "Health check     : https://${KAVACH_DOMAIN}/healthz"
