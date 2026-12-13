#!/usr/bin/env bash
# Appends a made-up, reproducible "Order date" column to the sample CSV. See README.md.
set -euo pipefail

{
  IFS= read -r header
  header=${header%$'\r'}
  [[ $header == "Product type,SKU,"* ]] || { echo "unexpected header" >&2; exit 1; }
  [[ $header != *",Order date" ]] || { echo "file already has Order date" >&2; exit 1; }
  printf '%s,Order date\n' "$header"
  while IFS= read -r line || [[ -n $line ]]; do
    line=${line%$'\r'}
    sku=${line#*,SKU}
    sku=${sku%%,*}
    printf '%s,%s\n' "$line" "$(date -u -d "2025-12-01 +$((10#$sku * 37 % 365)) days" +%F)"
  done
} < "${1:?usage: add-order-date.sh <input.csv>}"
