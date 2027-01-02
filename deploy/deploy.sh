#!/usr/bin/env bash
# Usage: deploy/deploy.sh dev|uat|prod IMAGE_TAG
# Backs up the database, starts the given images and waits for the API to be healthy.
set -euo pipefail
cd "$(dirname "$0")"
env_name=${1:?usage: deploy.sh dev|uat|prod IMAGE_TAG}
export IMAGE_TAG=${2:?usage: deploy.sh dev|uat|prod IMAGE_TAG}
case $env_name in dev) overlay=compose.dev.yml ;; uat|prod) overlay=compose.tls.yml ;; *) echo "unknown environment" >&2; exit 2 ;; esac
env_file=env/$env_name.env
[ -f "$env_file" ] || { echo "Missing deploy/$env_file (copy the .example file)" >&2; exit 2; }
compose() { docker compose --env-file "$env_file" -f compose.yml -f "$overlay" "$@"; }

# Production only takes a tag that has already been deployed to UAT on the record.
if [ "$env_name" = prod ] && [ "${UAT_APPROVED_TAG:-}" != "$IMAGE_TAG" ]; then
  echo "Set UAT_APPROVED_TAG=$IMAGE_TAG once UAT has signed off this build" >&2; exit 2
fi

if [ -n "$(compose ps -q db)" ]; then ./backup.sh "$env_name"; fi
compose up -d --no-build --wait   # the API applies database migrations before it starts serving
echo "$env_name now runs $IMAGE_TAG"
