#!/bin/bash
# Scan, commit, push the current branch. Usage: Tools/checkpoint.sh "message". Location workers stay on their own loc/<slug> branch.
set -euo pipefail; cd "$(dirname "$0")/.."
git add -A
bad=$(git diff --cached --name-only --diff-filter=AM | grep -iE '\.(jpe?g|png|webp|hdr|exr|blend|wav|mov|mp4|pem|key|env)$' | grep -vE '^(Handoff/renders|Shared/previews)/' || true)
sec=$(git diff --cached -U0 | grep -E '^\+' | grep -niE 'clarifi|cyrus\.david|BEGIN [A-Z ]*PRIVATE KEY|gh[pousr]_[A-Za-z0-9]{20}|sk-[A-Za-z0-9_-]{20}|AKIA[0-9A-Z]{16}' | grep -v "grep -niE" | cut -c1-120 || true)
big=$(git diff --cached --name-only --diff-filter=AM | while read -r f; do s=$(stat -c%s "$f"); [ "$s" -gt 5000000 ] && echo "$f $s" || true; done)
if [ -n "$bad$sec$big" ]; then git reset -q; printf 'REFUSED\nmedia: %s\nsecrets: %s\nlarge: %s\n' "$bad" "$sec" "$big"; exit 1; fi
git diff --cached --quiet && { echo "nothing new"; exit 0; }
git commit -qm "$1

Co-Authored-By: ${P992_COAUTHOR:-Claude Fable 5.2} <noreply@anthropic.com>
Claude-Session: ${P992_SESSION_URL:-https://claude.ai/code/session_01DqgjFZhmJwmc1csVTtW6n1}"
git push -q origin "HEAD:$(git branch --show-current)" 2>/dev/null || { echo "committed, PUSH FAILED"; exit 1; }
git log --oneline -1
