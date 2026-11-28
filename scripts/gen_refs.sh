#!/usr/bin/env bash
# Usage: gen_refs.sh SEED COUNT MAX_PAGE
# Prints a reproducible pseudo-random page-reference string, space separated.
# Bash seeds $RANDOM when it is assigned, so the same SEED always gives the same output.
set -euo pipefail

if [ "$#" -ne 3 ]; then
  echo "usage: $0 SEED COUNT MAX_PAGE" >&2
  exit 2
fi
for v in "$1" "$2" "$3"; do
  case "$v" in ''|*[!0-9]*) echo "all arguments must be non-negative integers" >&2; exit 2 ;; esac
done
seed="$1"; count="$2"; max_page="$3"
if [ "$count" -lt 1 ] || [ "$count" -gt 1000 ]; then
  echo "COUNT must be between 1 and 1000" >&2; exit 2
fi
if [ "$max_page" -gt 9999 ]; then
  echo "MAX_PAGE must be <= 9999" >&2; exit 2
fi

RANDOM="$seed"
out=()
for ((i = 0; i < count; i++)); do
  out+=( $(( RANDOM % (max_page + 1) )) )
done
echo "${out[*]}"
