#!/usr/bin/env bash
# Usage: deploy/backup.sh dev|uat|prod
set -euo pipefail
cd "$(dirname "$0")"
env_name=${1:?usage: backup.sh dev|uat|prod}
dir=${BACKUP_DIR:-$HOME/finedge-backups}
mkdir -p "$dir" && chmod 700 "$dir"
file=$dir/$env_name-$(date +%Y%m%d-%H%M%S).dump
umask 077
docker compose --env-file "env/$env_name.env" -f compose.yml exec -T db pg_dump -U finedge -Fc finedge > "$file.part"
mv "$file.part" "$file"
echo "Backup written to $file"
