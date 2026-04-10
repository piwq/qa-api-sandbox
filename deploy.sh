#!/bin/bash
set -e

SERVER="root@72.56.1.75"
REMOTE_DIR="/root/qa-api"

echo "==> Creating archive..."
cd ..
tar -czf qa-api.tar.gz \
  --exclude='qa-api/.venv' \
  --exclude='qa-api/__pycache__' \
  --exclude='qa-api/*.db' \
  --exclude='qa-api/.git' \
  qa-api

echo "==> Uploading to server..."
scp qa-api.tar.gz $SERVER:/root/

echo "==> Deploying..."
ssh $SERVER "
  cd /root &&
  docker compose -f home-schedule/docker-compose.yml down 2>/dev/null || true &&
  rm -rf qa-api &&
  tar -xzf qa-api.tar.gz &&
  cd qa-api &&
  docker compose up --build -d
"

echo "==> Done! http://72.56.1.75:8000"
