#!/usr/bin/env bash
# Usage: scripts/smoke_test.sh [base_url] [api_key]
BASE=${1:-http://localhost:8000}; KEY=${2:-}
H=(); [ -n "$KEY" ] && H=(-H "X-API-Key: $KEY")
echo "health:"; curl -fsS "$BASE/api/health"; echo
echo "stats:";  curl -fsS "${H[@]}" "$BASE/api/stats"; echo
echo "search:"; curl -fsS "${H[@]}" "$BASE/api/search?q=architecture" | head -c 300; echo
