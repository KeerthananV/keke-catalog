#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CATALOG="$ROOT/catalog/keerthu_recipes.json"
SIGNATURE="$ROOT/catalog/keerthu_recipes.sig"
: "${KEKE_CATALOG_PRIVATE_KEY_FILE:?Set KEKE_CATALOG_PRIVATE_KEY_FILE to the protected P-256 private key path}"

test -f "$KEKE_CATALOG_PRIVATE_KEY_FILE"
python3 "$ROOT/scripts/validate_keerthu_catalog.py" --skip-signature

TEMP_SIGNATURE="$(mktemp)"
trap 'rm -f "$TEMP_SIGNATURE"' EXIT
openssl dgst -sha256 -sign "$KEKE_CATALOG_PRIVATE_KEY_FILE" -out "$TEMP_SIGNATURE" "$CATALOG"
openssl base64 -A -in "$TEMP_SIGNATURE" > "$SIGNATURE"
printf '\n' >> "$SIGNATURE"
python3 "$ROOT/scripts/validate_keerthu_catalog.py"
