#!/bin/bash
# GitLab Mirror Sync Script
# Pulls latest from GitHub and pushes to GitLab for all mirrored repos.
# Runs as a cron job inside a Docker container on Coolify.

set -euo pipefail

REPOS_DIR="/data/repos"
LOG_FILE="/data/sync.log"
LOCK_FILE="/data/sync.lock"

log() { echo "[$(date -u '+%Y-%m-%d %H:%M:%S UTC')] $*" | tee -a "$LOG_FILE"; }

# Prevent concurrent runs
if [ -f "$LOCK_FILE" ]; then
    pid=$(cat "$LOCK_FILE")
    if kill -0 "$pid" 2>/dev/null; then
        log "ERROR: Sync already running (PID $pid). Exiting."
        exit 1
    fi
fi
echo $$ > "$LOCK_FILE"
trap 'rm -f "$LOCK_FILE"' EXIT

log "=== Starting mirror sync ==="

# Get all GitLab projects that were imported (have import_url set)
PROJECTS=$(curl -s "${GITLAB_URL}/api/v4/projects?per_page=100&page=1&imported=true" \
    -H "PRIVATE-TOKEN: ${GITLAB_TOKEN}" 2>/dev/null || echo "[]")

# Paginate through all projects
PAGE=1
ALL_PROJECTS="[]"
while true; do
    BATCH=$(curl -s "${GITLAB_URL}/api/v4/projects?per_page=100&page=${PAGE}" \
        -H "PRIVATE-TOKEN: ${GITLAB_TOKEN}" 2>/dev/null)

    COUNT=$(echo "$BATCH" | python3 -c "import json,sys; print(len(json.load(sys.stdin)))" 2>/dev/null || echo "0")

    if [ "$COUNT" = "0" ]; then
        break
    fi

    if [ "$PAGE" = "1" ]; then
        ALL_PROJECTS="$BATCH"
    else
        ALL_PROJECTS=$(echo "$ALL_PROJECTS" "$BATCH" | python3 -c "
import json, sys
chunks = sys.stdin.read().split('][')
all_items = []
for i, chunk in enumerate(chunks):
    if i == 0: chunk = chunk + ']'
    elif i == len(chunks)-1: chunk = '[' + chunk
    else: chunk = '[' + chunk + ']'
    all_items.extend(json.loads(chunk))
print(json.dumps(all_items))
" 2>/dev/null)
    fi

    PAGE=$((PAGE + 1))
    if [ "$PAGE" -gt 10 ]; then break; fi  # Safety limit
done

TOTAL=$(echo "$ALL_PROJECTS" | python3 -c "import json,sys; print(len(json.load(sys.stdin)))" 2>/dev/null || echo "0")
log "Found $TOTAL projects to sync"

# Process each project
SUCCESS=0
FAILED=0
SKIPPED=0

echo "$ALL_PROJECTS" | python3 -c "
import json, sys
projects = json.load(sys.stdin)
for p in projects:
    import_url = p.get('import_url') or ''
    http_url = p.get('http_url_to_repo', '')
    path = p.get('path_with_namespace', '')
    # Extract GitHub URL from import_url (strip oauth2 token)
    if 'github.com' in import_url:
        # import_url format: https://oauth2:TOKEN@github.com/org/repo.git
        parts = import_url.split('@')
        if len(parts) > 1:
            github_url = 'https://' + parts[1]
        else:
            github_url = import_url
    else:
        github_url = ''
    print(f'{path}||{github_url}||{http_url}')
" 2>/dev/null | while IFS='||' read -r GL_PATH GITHUB_URL GL_URL; do
    if [ -z "$GITHUB_URL" ] || [ -z "$GL_PATH" ]; then
        SKIPPED=$((SKIPPED + 1))
        continue
    fi

    REPO_DIR="$REPOS_DIR/$(echo "$GL_PATH" | tr '/' '_')"

    # Add GitHub auth to URL
    GITHUB_AUTH_URL=$(echo "$GITHUB_URL" | sed "s|https://|https://oauth2:${GITHUB_TOKEN}@|")
    GL_AUTH_URL=$(echo "$GL_URL" | sed "s|https://|https://oauth2:${GITLAB_TOKEN}@|")

    if [ ! -d "$REPO_DIR" ]; then
        # First time: bare clone from GitHub
        log "  CLONE $GL_PATH"
        if git clone --bare --quiet "$GITHUB_AUTH_URL" "$REPO_DIR" 2>/dev/null; then
            cd "$REPO_DIR"
            git remote add gitlab "$GL_AUTH_URL" 2>/dev/null || git remote set-url gitlab "$GL_AUTH_URL"
            cd /
        else
            log "  FAIL clone $GL_PATH"
            FAILED=$((FAILED + 1))
            continue
        fi
    fi

    # Fetch from GitHub and push to GitLab
    cd "$REPO_DIR"

    if git fetch --all --prune --quiet 2>/dev/null; then
        if git push gitlab --mirror --quiet 2>/dev/null; then
            SUCCESS=$((SUCCESS + 1))
        else
            log "  FAIL push $GL_PATH"
            FAILED=$((FAILED + 1))
        fi
    else
        log "  FAIL fetch $GL_PATH"
        FAILED=$((FAILED + 1))
    fi

    cd /
done

log "=== Sync complete: $SUCCESS ok, $FAILED failed, $SKIPPED skipped ==="

# Trim log file to last 1000 lines
if [ -f "$LOG_FILE" ]; then
    tail -1000 "$LOG_FILE" > "${LOG_FILE}.tmp" && mv "${LOG_FILE}.tmp" "$LOG_FILE"
fi
