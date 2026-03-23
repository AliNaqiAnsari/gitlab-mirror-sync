#!/bin/bash
# GitLab Mirror Sync Script
# Pulls latest from GitHub and pushes to GitLab for all mirrored repos.

REPOS_DIR="/data/repos"
LOG_FILE="/data/sync.log"

log() { echo "[$(date -u '+%Y-%m-%d %H:%M:%S UTC')] $*" | tee -a "$LOG_FILE"; }

mkdir -p "$REPOS_DIR"

log "=== Starting mirror sync ==="

# Get all projects from GitLab (paginated)
PAGE=1
SUCCESS=0
FAILED=0
TOTAL=0

while true; do
    BATCH=$(curl -sf "${GITLAB_URL}/api/v4/projects?per_page=100&page=${PAGE}" \
        -H "PRIVATE-TOKEN: ${GITLAB_TOKEN}" 2>/dev/null)

    if [ -z "$BATCH" ] || [ "$BATCH" = "[]" ]; then
        break
    fi

    # Process each project in this page
    echo "$BATCH" | python3 -c "
import json, sys
projects = json.load(sys.stdin)
for p in projects:
    import_url = p.get('import_url') or ''
    http_url = p.get('http_url_to_repo', '')
    path = p.get('path_with_namespace', '')
    if 'github.com' in import_url:
        parts = import_url.split('@')
        github_url = 'https://' + parts[1] if len(parts) > 1 else import_url
    else:
        github_url = ''
    if github_url and path:
        print(f'{path}|{github_url}|{http_url}')
" 2>/dev/null | while IFS='|' read -r GL_PATH GITHUB_URL GL_URL; do
        TOTAL=$((TOTAL + 1))
        REPO_DIR="$REPOS_DIR/$(echo "$GL_PATH" | tr '/' '_')"

        GITHUB_AUTH_URL=$(echo "$GITHUB_URL" | sed "s|https://|https://oauth2:${GITHUB_TOKEN}@|")
        GL_AUTH_URL=$(echo "$GL_URL" | sed "s|https://|https://oauth2:${GITLAB_TOKEN}@|")

        if [ ! -d "$REPO_DIR" ]; then
            git clone --bare --quiet "$GITHUB_AUTH_URL" "$REPO_DIR" 2>/dev/null
            if [ $? -ne 0 ]; then
                log "  FAIL clone $GL_PATH"
                FAILED=$((FAILED + 1))
                continue
            fi
            cd "$REPO_DIR"
            git remote add gitlab "$GL_AUTH_URL" 2>/dev/null || git remote set-url gitlab "$GL_AUTH_URL"
            cd /
        fi

        cd "$REPO_DIR" 2>/dev/null || continue

        # Update origin URL with current token
        git remote set-url origin "$GITHUB_AUTH_URL" 2>/dev/null

        if git fetch --all --prune --quiet 2>/dev/null; then
            if git push gitlab --all --force --quiet 2>/dev/null && git push gitlab --tags --force --quiet 2>/dev/null; then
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

    PAGE=$((PAGE + 1))
    if [ "$PAGE" -gt 10 ]; then break; fi
done

log "=== Sync complete ==="

# Trim log
if [ -f "$LOG_FILE" ]; then
    tail -500 "$LOG_FILE" > "${LOG_FILE}.tmp" && mv "${LOG_FILE}.tmp" "$LOG_FILE"
fi
