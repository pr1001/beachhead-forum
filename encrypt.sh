#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
SRC_DIR="$SCRIPT_DIR/src"
OUT_DIR="$SCRIPT_DIR/docs"

if [ ! -d "$SRC_DIR" ]; then
  echo "No src/ directory found."
  exit 1
fi

# Encrypt the single index.html from src/ into docs/
if [ ! -f "$SRC_DIR/index.html" ]; then
  echo "No index.html found in src/"
  exit 1
fi

echo "Encrypting src/index.html..."

npx staticrypt "$SRC_DIR/index.html" \
  -d "$OUT_DIR" \
  --short \
  --remember 30 \
  --label "beachhead-forum" \
  --template-title "Beachhead Archive" \
  --template-instructions "Enter the password to access the Beachhead forum archive."

echo "Done! Encrypted file at docs/index.html"
