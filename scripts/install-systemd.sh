#!/usr/bin/env bash
# Render a systemd user unit from the example, replacing path placeholders.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
STRATA_DIR="${STRATA_DIR:-$HOME/Strata}"
HOME_DIR="${HOME_DIR:-$HOME}"
PORT="${STRATA_PORT:-8090}"
OUT="${1:-$HOME/.config/systemd/user/strata.service}"

mkdir -p "$(dirname "$OUT")"
sed \
  -e "s|__HOME__|$HOME_DIR|g" \
  -e "s|__STRATA_DIR__|$STRATA_DIR|g" \
  -e "s|__PORT__|$PORT|g" \
  "$ROOT/systemd/strata.service.example" > "$OUT"
echo "Wrote $OUT"
echo "Enable with: systemctl --user daemon-reload && systemctl --user enable --now strata.service"
