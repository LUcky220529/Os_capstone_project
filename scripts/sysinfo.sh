#!/usr/bin/env bash
# Print host facts as key=value lines (parsed by osim/bashbridge.py).
# Every probe has a fallback (Linux /proc first, then macOS sysctl) so the script never fails.
set -u

kv() { printf '%s=%s\n' "$1" "$2"; }

kv hostname   "$(hostname 2>/dev/null || echo unknown)"
kv kernel     "$(uname -sr 2>/dev/null || echo unknown)"
kv cpu_count  "$(nproc 2>/dev/null || sysctl -n hw.ncpu 2>/dev/null || echo 1)"

if [ -r /proc/meminfo ]; then
  kv mem_total_mb "$(awk '/^MemTotal:/     {printf "%d", $2/1024}' /proc/meminfo)"
  kv mem_free_mb  "$(awk '/^MemAvailable:/ {printf "%d", $2/1024}' /proc/meminfo)"
elif command -v sysctl >/dev/null 2>&1 && sysctl -n hw.memsize >/dev/null 2>&1; then
  kv mem_total_mb "$(( $(sysctl -n hw.memsize) / 1024 / 1024 ))"
  kv mem_free_mb  unknown
else
  kv mem_total_mb unknown
  kv mem_free_mb  unknown
fi

if [ -r /proc/loadavg ]; then
  kv load_avg "$(cut -d' ' -f1-3 /proc/loadavg)"
else
  kv load_avg "$(uptime 2>/dev/null | sed -e 's/.*load averages*: *//' -e 's/,//g' || echo unknown)"
fi

kv root_disk_mb "$(df -Pm / 2>/dev/null | awk 'NR==2 {print $2}')"
