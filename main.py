#!/usr/bin/env python3
"""OS Resource-Management Simulator - entry point.

    python3 main.py                 interactive menu
    python3 main.py analyze         run every module on the common datasets
    python3 main.py sched|pages|alloc|banker|detect|disk|procs|genrefs|sysinfo|logsummary

Exit codes: 0 success, 2 invalid input / data / helper-script error, 1 unexpected error.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Callable, Optional

from osim import analysis, bashbridge, deadlock, disk, memory, reporting, scheduler
from osim.common import OSSimError, InvalidInputError, ROOT, get_logger, load_json, require_int

DATA = ROOT / "data"


# ==========================================================================
# Command handlers (shared by the CLI sub-commands and the menu)
# ==========================================================================
def do_sched(file: str, quantum: Optional[int]) -> None:
    procs, file_q = scheduler.parse_workload(load_json(file))
    q = file_q if quantum is None else require_int(quantum, "quantum", 1, scheduler.MAX_BURST)
    results = scheduler.run_all(procs, q)
    for r in results:
        print(reporting.schedule_detail(r), end="\n\n")
    print(reporting.schedule_comparison(results))


def do_pages(file: str, frames: Optional[int]) -> None:
    refs, file_frames, _ = memory.parse_page_input(load_json(file))
    n = file_frames if frames is None else require_int(frames, "frames", 1, memory.MAX_FRAMES)
    print(f"Reference string ({len(refs)}): {' '.join(map(str, refs))}\n")
    results = [memory.simulate_pages(a, refs, n) for a in memory.PAGE_ALGORITHMS]
    for r in results:
        print(reporting.page_detail(r), end="\n\n")
    print(reporting.page_comparison(results))


def do_alloc(file: str) -> None:
    parts, reqs = memory.parse_allocation_input(load_json(file))
    print(f"Partitions: {parts}\nRequests  : {reqs}\n")
    for s in memory.ALLOC_STRATEGIES:
        print(reporting.allocation_detail(memory.allocate(s, parts, reqs)), end="\n\n")


def _parse_request_text(text: str) -> tuple[str, list[int]]:
    parts = text.split()
    if len(parts) < 2:
        raise InvalidInputError("request format is: PID n1 n2 ... (e.g. P1 1 0 2)")
    return parts[0], [require_int(p, "request value", 0) for p in parts[1:]]


def do_banker(file: str, extra: Optional[str]) -> None:
    data = load_json(file)
    state = deadlock.BankerState.from_dict(data)
    print(reporting.banker_state_text(state), end="\n\n")
    print(reporting.safety_text(deadlock.safety_check(state)), end="\n\n")
    todo = [(r["pid"], r["request"]) for r in data.get("requests", [])]
    if extra:
        todo.append(_parse_request_text(extra))
    if todo:
        print("Requests are processed in order; a granted request changes the state for the next one.")
    for pid, vec in todo:
        res = deadlock.request_resources(state, pid, vec)
        print(reporting.request_text(pid, vec, res))
        if res.granted and res.new_state is not None:
            state = res.new_state


def do_detect(file: str) -> None:
    d = load_json(file)
    for sc in d["scenarios"]:
        res = deadlock.detect_deadlock(d["available"], d["allocation"], sc["request"], d.get("processes"))
        print(reporting.detection_text(sc["name"], res))


def do_disk(file: str, head: Optional[int], direction: Optional[str]) -> None:
    info = disk.parse_disk_input(load_json(file))
    if head is not None:
        info["head"] = require_int(head, "head", 0, info["disk_size"] - 1)
    if direction:
        info["direction"] = direction.lower()
    print(f"Disk size={info['disk_size']}  head={info['head']}  direction={info['direction']}  "
          f"requests={info['requests']}\n")
    print(reporting.disk_comparison(
        disk.run_all(info["requests"], info["head"], info["disk_size"], info["direction"])))


def do_procs(limit: int, quantum: int = 4) -> None:
    rows, procs = bashbridge.live_processes(limit)
    print(reporting.format_table(
        ["PID", "Nice", "RSS (KB)", "Age (s)", "Command"],
        [(r["pid"], r["nice"], r["rss_kb"], r["etimes"], r["command"]) for r in rows],
        title="Live process snapshot (collected by scripts/proc_snapshot.sh)"))
    print("\nMapped to scheduler workload (burst = 1 per 20 MB RSS, priority from nice):")
    print(reporting.format_table(
        ["Process", "Arrival", "Burst", "Priority"], [(p.pid, p.arrival, p.burst, p.priority) for p in procs]))
    print()
    print(reporting.schedule_comparison(scheduler.run_all(procs, quantum)))


def do_genrefs(seed: int, count: int, max_page: int, frames: int) -> None:
    refs = bashbridge.generate_reference_string(seed, count, max_page)
    print(f"Bash-generated reference string (seed={seed}): {' '.join(map(str, refs))}\n")
    print(reporting.page_comparison([memory.simulate_pages(a, refs, frames) for a in memory.PAGE_ALGORITHMS]))


def do_sysinfo() -> None:
    info = bashbridge.system_summary()
    print(reporting.format_table(["Property", "Value"], list(info.items()),
                                 title="Host information (scripts/sysinfo.sh)"))


def do_logsummary() -> None:
    print(bashbridge.log_summary())


def do_analyze(out: str) -> None:
    result = analysis.run_full_analysis(Path(out))
    print(result["_text"])
    print(f"\nTables, charts and results.json written under {out}/")


# ==========================================================================
# Interactive menu
# ==========================================================================
MENU = """
==============================================
  OS RESOURCE-MANAGEMENT SIMULATOR
==============================================
  1. CPU scheduling        (FCFS, SJF, SRTF, Priority, RR)
  2. Page replacement      (FIFO, LRU, OPT)
  3. Memory allocation     (first / best / worst fit)
  4. Deadlock - Banker's algorithm
  5. Deadlock - detection
  6. Disk scheduling       (FCFS, SSTF, SCAN, C-SCAN, LOOK, C-LOOK)
  7. Live process snapshot (Bash) -> scheduler
  8. Generate page references with Bash -> paging
  9. Full analysis + charts
 10. Host info (Bash)
 11. Activity-log summary (Bash)
  0. Exit
"""


def ask(prompt: str, default: str = "") -> str:
    shown = f"{prompt} [{default}]: " if default else f"{prompt}: "
    answer = input(shown).strip()
    print(f"  -> {answer or default}") if not sys.stdin.isatty() else None
    return answer or default


def _menu_action(choice: str) -> bool:
    """Run one menu choice. Returns False when the user chose to exit."""
    if choice == "0":
        return False
    if choice == "1":
        q = ask("Time quantum (blank = file value)")
        do_sched(ask("Process file", str(DATA / "processes.json")), int(q) if q else None)
    elif choice == "2":
        f = ask("Frames (blank = file value)")
        do_pages(ask("Page file", str(DATA / "page_refs.json")), int(f) if f else None)
    elif choice == "3":
        do_alloc(ask("Allocation file", str(DATA / "alloc.json")))
    elif choice == "4":
        extra = ask("Extra request 'PID n1 n2 n3' (blank = none)")
        do_banker(ask("Banker file", str(DATA / "banker.json")), extra or None)
    elif choice == "5":
        do_detect(ask("Detection file", str(DATA / "detection.json")))
    elif choice == "6":
        d = ask("Direction up/down (blank = file value)")
        do_disk(ask("Disk file", str(DATA / "disk.json")), None, d or None)
    elif choice == "7":
        do_procs(int(ask("How many processes", "6")))
    elif choice == "8":
        do_genrefs(int(ask("Seed", "42")), int(ask("Length", "15")),
                   int(ask("Highest page number", "6")), int(ask("Frames", "3")))
    elif choice == "9":
        do_analyze(ask("Output directory", str(ROOT / "outputs")))
    elif choice == "10":
        do_sysinfo()
    elif choice == "11":
        do_logsummary()
    else:
        raise InvalidInputError(f"'{choice}' is not a menu option (choose 0-11)")
    return True


def menu() -> int:
    log = get_logger()
    log.info("Interactive menu started")
    while True:
        print(MENU)
        try:
            choice = input("Select an option: ").strip()
        except EOFError:
            print("\n(end of input)")
            break
        if not sys.stdin.isatty():
            print(f"  -> {choice}")
        try:
            if not _menu_action(choice):
                break
        except OSSimError as exc:
            log.warning("Menu option %s rejected: %s", choice, exc)
            print(f"\n[ERROR] {exc}")
        except ValueError as exc:
            log.warning("Menu option %s: bad number: %s", choice, exc)
            print(f"\n[ERROR] please enter a whole number ({exc})")
        except EOFError:
            print("\n(end of input)")
            break
        except KeyboardInterrupt:
            print("\nInterrupted.")
            break
    log.info("Interactive menu closed")
    print("Goodbye.")
    return 0


# ==========================================================================
# CLI
# ==========================================================================
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="OS resource-management simulator (Python + Bash)")
    sub = p.add_subparsers(dest="cmd")

    s = sub.add_parser("sched", help="CPU scheduling comparison")
    s.add_argument("--file", default=str(DATA / "processes.json"))
    s.add_argument("--quantum", type=int)
    s = sub.add_parser("pages", help="page replacement")
    s.add_argument("--file", default=str(DATA / "page_refs.json"))
    s.add_argument("--frames", type=int)
    s = sub.add_parser("alloc", help="contiguous allocation")
    s.add_argument("--file", default=str(DATA / "alloc.json"))
    s = sub.add_parser("banker", help="Banker's algorithm")
    s.add_argument("--file", default=str(DATA / "banker.json"))
    s.add_argument("--request", help="extra request, e.g. 'P1 1 0 2'")
    s = sub.add_parser("detect", help="deadlock detection")
    s.add_argument("--file", default=str(DATA / "detection.json"))
    s = sub.add_parser("disk", help="disk scheduling")
    s.add_argument("--file", default=str(DATA / "disk.json"))
    s.add_argument("--head", type=int)
    s.add_argument("--direction", choices=["up", "down"])
    s = sub.add_parser("procs", help="live process snapshot via Bash")
    s.add_argument("--limit", type=int, default=6)
    s = sub.add_parser("genrefs", help="Bash-generated reference string")
    s.add_argument("--seed", type=int, default=42)
    s.add_argument("--count", type=int, default=15)
    s.add_argument("--max-page", type=int, default=6)
    s.add_argument("--frames", type=int, default=3)
    sub.add_parser("sysinfo", help="host info via Bash")
    sub.add_parser("logsummary", help="activity-log summary via Bash")
    s = sub.add_parser("analyze", help="full analysis, tables and charts")
    s.add_argument("--out", default=str(ROOT / "outputs"))
    return p


def main(argv: Optional[list[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    log = get_logger()
    handlers: dict[str, Callable[[], None]] = {}
    if args.cmd:
        handlers = {
            "sched": lambda: do_sched(args.file, args.quantum),
            "pages": lambda: do_pages(args.file, args.frames),
            "alloc": lambda: do_alloc(args.file),
            "banker": lambda: do_banker(args.file, args.request),
            "detect": lambda: do_detect(args.file),
            "disk": lambda: do_disk(args.file, args.head, args.direction),
            "procs": lambda: do_procs(args.limit),
            "genrefs": lambda: do_genrefs(args.seed, args.count, args.max_page, args.frames),
            "sysinfo": do_sysinfo,
            "logsummary": do_logsummary,
            "analyze": lambda: do_analyze(args.out),
        }
    if not args.cmd:
        return menu()
    try:
        log.info("Command '%s' started", args.cmd)
        handlers[args.cmd]()
        log.info("Command '%s' finished", args.cmd)
        return 0
    except OSSimError as exc:
        log.error("Command '%s' failed: %s", args.cmd, exc)
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 2
    except Exception as exc:  # last-resort guard: log it, never show a raw traceback
        log.exception("Unexpected failure in '%s'", args.cmd)
        print(f"[UNEXPECTED ERROR] {type(exc).__name__}: {exc} (see logs/activity.log)", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
