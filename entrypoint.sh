#!/bin/bash
# Entrypoint: run sync on a cron schedule
# SYNC_CRON env var controls the schedule (default: daily at 2 AM UTC)

set -euo pipefail

CRON_SCHEDULE="${SYNC_CRON:-0 */6 * * *}"

mkdir -p /data/repos

echo "GitLab Mirror Sync Service"
echo "Schedule: $CRON_SCHEDULE"
echo "GitLab: $GITLAB_URL"
echo ""

# Write env vars to a file so cron can access them
printenv | grep -E '^(GITLAB_|GITHUB_|SYNC_|PATH=)' > /app/env.sh
sed -i 's/^/export /' /app/env.sh

# Create cron job
echo "$CRON_SCHEDULE source /app/env.sh && /app/sync.sh >> /data/sync.log 2>&1" > /etc/crontabs/root

# Run initial sync on startup
echo "Running initial sync..."
/app/sync.sh

# Start cron daemon in foreground
echo "Starting cron daemon..."
exec crond -f -l 2
