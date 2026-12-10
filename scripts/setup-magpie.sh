#!/usr/bin/env bash
# Add/update a local Strata provider in Magpie and make it first in a group.
# Requires: magpie, jq. Existing group members keep their order.
set -euo pipefail

STRATA_URL="${STRATA_URL:-http://127.0.0.1:8090/v1}"
STRATA_MODEL="${STRATA_MODEL:-qwen4:35b}"
STRATA_GROUP="${STRATA_GROUP:-never-stuck}"
MAGPIE_CONFIG="${MAGPIE_CONFIG:-$HOME/.config/magpie/providers.json}"

if [ -z "${STRATA_API_KEY:-}" ] && [ -f "$HOME/Strata/.strata-cli.env" ]; then
  STRATA_API_KEY="$(sed -n 's/^API_KEY=//p' "$HOME/Strata/.strata-cli.env")"
fi
[ -n "${STRATA_API_KEY:-}" ] || { echo "Set STRATA_API_KEY first." >&2; exit 1; }
command -v magpie >/dev/null
command -v jq >/dev/null

models="$STRATA_MODEL"
if [ -f "$MAGPIE_CONFIG" ] && jq -e --arg group "$STRATA_GROUP" '.groups[]? | select(.id == $group)' "$MAGPIE_CONFIG" >/dev/null; then
  members="$(jq -r --arg group "$STRATA_GROUP" --arg model "strata/$STRATA_MODEL" '.groups[] | select(.id == $group) | .members | map(select(. != $model)) | join(",")' "$MAGPIE_CONFIG")"
  models="strata/$STRATA_MODEL${members:+,$members}"
fi

if magpie provider show strata >/dev/null 2>&1; then
  magpie provider set strata "url=$STRATA_URL" "key=$STRATA_API_KEY" "models=$STRATA_MODEL"
else
  magpie provider add strata "url=$STRATA_URL" "key=$STRATA_API_KEY" "models=$STRATA_MODEL"
fi
magpie provider refresh strata
magpie provider set strata context=32768
magpie group set "$STRATA_GROUP" "models=$models"

echo "Configured: group/$STRATA_GROUP starts with strata/$STRATA_MODEL"
