#!/usr/bin/env bash
# Usage: log_summary.sh [LOGFILE]
# Summarises the activity log with grep/awk/sort/uniq.
set -euo pipefail

log="${1:-${OSIM_LOG_FILE:-$(dirname "$0")/../logs/activity.log}}"

if [ ! -f "$log" ]; then
  echo "No activity log found at $log" >&2
  exit 4
fi

echo "Activity log : $log"
echo "Total entries: $(wc -l < "$log" | tr -d ' ')"
echo
echo "Entries by level:"
awk -F' [|] ' '{gsub(/ /, "", $2); c[$2]++} END {for (k in c) printf "  %-8s %d\n", k, c[k]}' "$log" | sort
echo
echo "Entries by module:"
awk -F' [|] ' '{gsub(/ /, "", $3); c[$3]++} END {for (k in c) printf "  %-10s %d\n", k, c[k]}' "$log" | sort
echo
echo "Most recent warnings/errors:"
if grep -E '[|] (WARNING|ERROR)' "$log" >/dev/null 2>&1; then
  grep -E '[|] (WARNING|ERROR)' "$log" | tail -n 5 | sed 's/^/  /'
else
  echo "  (none)"
fi
