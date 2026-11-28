#!/usr/bin/env bash
# Usage: proc_snapshot.sh [N]
# Prints the N largest processes (by resident memory) as CSV:
#   pid,nice,rss_kb,etimes_s,command
#
# Works with GNU/Linux `ps` (etimes) and BSD/macOS `ps` (etime = [[dd-]hh:]mm:ss, converted here).
# Test hook: OSIM_PS_BSD_FIXTURE=<file> parses that file as BSD-style `ps` output instead of running ps.
set -euo pipefail

limit="${1:-8}"
case "$limit" in
  ''|*[!0-9]*) echo "limit must be a positive integer" >&2; exit 2 ;;
esac
if [ "$limit" -lt 1 ]; then echo "limit must be >= 1" >&2; exit 2; fi

# BSD ps prints etime as [[dd-]hh:]mm:ss and the full path in comm; normalise both.
bsd_to_csv() {
  awk '
    function secs(t,   a, p, n, d, h, m, s) {
      d = 0
      if (index(t, "-")) { split(t, a, "-"); d = a[1]; t = a[2] }
      n = split(t, p, ":")
      if (n == 3)      { h = p[1]; m = p[2]; s = p[3] }
      else if (n == 2) { h = 0;    m = p[1]; s = p[2] }
      else             { h = 0;    m = 0;    s = p[1] }
      return ((d * 24 + h) * 60 + m) * 60 + s
    }
    NF >= 5 {
      nice = ($2 == "-" || $2 == "") ? 0 : $2
      cmd = $5
      for (i = 6; i <= NF; i++) cmd = cmd "_" $i
      gsub(",", "_", cmd); sub(".*/", "", cmd)
      printf "%s,%s,%s,%d,%s\n", $1, nice, $3, secs($4), cmd
    }'
}

if [ -n "${OSIM_PS_BSD_FIXTURE:-}" ]; then
  [ -f "$OSIM_PS_BSD_FIXTURE" ] || { echo "fixture not found" >&2; exit 3; }
  bsd_to_csv < "$OSIM_PS_BSD_FIXTURE" | sort -t, -k3,3nr | head -n "$limit"
  exit 0
fi

if ! command -v ps >/dev/null 2>&1; then
  echo "ps command not available" >&2
  exit 3
fi

if ps -eo pid=,etimes= >/dev/null 2>&1; then
  # GNU procps (Linux)
  ps -eo pid=,ni=,rss=,etimes=,comm= --sort=-rss \
    | awk '{
        nice = ($2 == "-") ? 0 : $2
        cmd = $5
        for (i = 6; i <= NF; i++) cmd = cmd "_" $i
        gsub(",", "_", cmd)
        printf "%s,%s,%s,%s,%s\n", $1, nice, $3, $4, cmd
      }' \
    | head -n "$limit"
else
  # BSD / macOS
  ps -axo pid=,nice=,rss=,etime=,comm= | bsd_to_csv | sort -t, -k3,3nr | head -n "$limit"
fi
