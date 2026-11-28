#!/usr/bin/env bash
# run.sh - Bash driver for the OS Resource-Management Simulator.
#
#   ./run.sh check      verify Python, libraries and helper scripts
#   ./run.sh menu       start the interactive menu
#   ./run.sh demo       run every module on the common datasets (tables + charts)
#   ./run.sh test       run the automated test-suite
#   ./run.sh evidence   regenerate output traces and screenshots in outputs/ and screenshots/
#   ./run.sh all        check -> test -> demo -> evidence   (what to run before submitting)
#
set -euo pipefail
cd "$(dirname "$0")"

PY="${PYTHON:-python3}"
TRACES="outputs/traces"
SHOTS="screenshots"

say() { printf '\n\033[1m== %s ==\033[0m\n' "$*"; }
die() { echo "ERROR: $*" >&2; exit 1; }

check_env() {
  say "Environment check"
  command -v "$PY" >/dev/null 2>&1 || die "$PY not found (set PYTHON=/path/to/python3)"
  "$PY" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' \
    || die "Python 3.10 or newer is required (found $("$PY" --version 2>&1))"
  echo "Python      : $("$PY" --version 2>&1)"
  for mod in matplotlib pytest; do
    "$PY" -c "import $mod" 2>/dev/null || die "Python package '$mod' missing: pip install -r requirements.txt"
    echo "Package     : $mod OK"
  done
  for s in sysinfo proc_snapshot gen_refs log_summary; do
    [ -f "scripts/$s.sh" ] || die "scripts/$s.sh is missing"
    chmod +x "scripts/$s.sh"
  done
  echo "Bash scripts: OK ($(bash --version | head -n 1))"
  mkdir -p logs outputs/tables outputs/charts "$TRACES" "$SHOTS"
}

run_tests() {
  say "Running tests"
  "$PY" -m pytest -v
}

run_demo() {
  say "Full analysis"
  "$PY" main.py analyze
}

# capture NAME TITLE CMD...   -> writes outputs/traces/NAME.txt (stdout+stderr, exit code appended)
capture() {
  local name="$1" title="$2"; shift 2
  local file="$TRACES/$name.txt" rc=0
  { echo "\$ $title"; "$@" 2>&1 || rc=$?; echo "[exit code: $rc]"; } > "$file" || true
}

# capture_stdin NAME TITLE INPUTFILE CMD...
capture_stdin() {
  local name="$1" title="$2" input="$3"; shift 3
  local file="$TRACES/$name.txt" rc=0
  { echo "\$ $title"; "$@" < "$input" 2>&1 || rc=$?; echo "[exit code: $rc]"; } > "$file" || true
}

shot() {  # shot NAME TITLE SOURCE [render options]
  local name="$1" title="$2" src="$3"; shift 3
  "$PY" tools/render_terminal.py "$src" "$SHOTS/$name.png" --title "$title" "$@"
}

make_evidence() {
  say "Capturing output traces"
  rm -f "$TRACES"/*.txt
  capture_stdin 01_menu_session "python3 main.py < samples/menu_input.txt" samples/menu_input.txt "$PY" main.py
  capture 02_full_analysis "python3 main.py analyze" "$PY" main.py analyze
  capture 03_scheduling "python3 main.py sched" "$PY" main.py sched
  capture 04_paging "python3 main.py pages" "$PY" main.py pages
  capture 05_banker "python3 main.py banker" "$PY" main.py banker
  capture 06_disk "python3 main.py disk" "$PY" main.py disk
  capture 07_tests "python3 -m pytest -v" "$PY" -m pytest -v

  # error handling: every command below is EXPECTED to fail cleanly (exit code 2)
  {
    echo "\$ error-handling demonstration (invalid and malformed inputs)"
    for pair in "sched data/invalid/bad_processes.json" "banker data/invalid/bad_banker.json" \
                "disk data/invalid/bad_disk.json" "pages data/invalid/malformed.json" \
                "alloc data/not_a_file.json"; do
      set -- $pair
      echo; echo "\$ python3 main.py $1 --file $2"
      rc=0; "$PY" main.py "$1" --file "$2" 2>&1 || rc=$?
      echo "[exit code: $rc]"
    done
    echo; echo "\$ python3 main.py sched --quantum 0"
    rc=0; "$PY" main.py sched --quantum 0 2>&1 || rc=$?; echo "[exit code: $rc]"
    echo; echo "\$ python3 main.py banker --request 'P1 9 9 9'"
    rc=0; out=$("$PY" main.py banker --request 'P1 9 9 9' 2>&1) || rc=$?
    echo "$out" | tail -n 1; echo "[exit code: $rc]"
    echo; echo "\$ bash scripts/gen_refs.sh x 1 1"
    rc=0; bash scripts/gen_refs.sh x 1 1 2>&1 || rc=$?; echo "[exit code: $rc]"
  } > "$TRACES/08_error_handling.txt"

  {
    echo "\$ Bash integration"
    echo; echo "\$ bash scripts/sysinfo.sh";            bash scripts/sysinfo.sh
    echo; echo "\$ python3 main.py procs --limit 5";    "$PY" main.py procs --limit 5
    echo; echo "\$ python3 main.py genrefs --seed 42";  "$PY" main.py genrefs --seed 42
    echo; echo "\$ python3 main.py logsummary";         "$PY" main.py logsummary
  } > "$TRACES/09_bash_integration.txt" 2>&1

  say "Rendering screenshots"
  rm -f "$SHOTS"/*.png
  "$PY" - <<'PYEOF'
import re, pathlib
menu = pathlib.Path("outputs/traces/01_menu_session.txt").read_text().splitlines()
start = next(i for i, l in enumerate(menu) if "OS RESOURCE-MANAGEMENT SIMULATOR" in l) - 1
pathlib.Path("outputs/traces/_menu_head.txt").write_text("\n".join(menu[start:start + 22]) + "\n")
PYEOF
  shot 01_menu "python3 main.py  (interactive menu)" "$TRACES/_menu_head.txt"
  shot 02_scheduling_comparison "python3 main.py sched" "$TRACES/03_scheduling.txt" --tail 14
  shot 03_paging "python3 main.py pages" "$TRACES/04_paging.txt" --tail 26
  shot 04_banker "python3 main.py banker" "$TRACES/05_banker.txt" --tail 22
  shot 05_disk "python3 main.py disk" "$TRACES/06_disk.txt"
  shot 06_error_handling "error handling" "$TRACES/08_error_handling.txt" --head 46
  shot 07_tests "python3 -m pytest -v" "$TRACES/07_tests.txt" --tail 20
  shot 08_bash_integration "Bash integration" "$TRACES/09_bash_integration.txt" --head 44
  rm -f "$TRACES/_menu_head.txt"
  echo "Traces in $TRACES/ ; screenshots in $SHOTS/"
}

case "${1:-help}" in
  check)    check_env ;;
  menu)     check_env; "$PY" main.py ;;
  demo)     check_env; run_demo ;;
  test)     check_env; run_tests ;;
  evidence) check_env; make_evidence ;;
  all)      check_env; run_tests; run_demo; make_evidence
            say "Done"; echo "Open outputs/ and screenshots/, then build the report: $PY report/build_report.py" ;;
  *)        sed -n '2,11p' "$0" ;;
esac
