"""Bridge between Python and the Bash helper scripts in ./scripts.

Python never builds a shell command line from free text: arguments are
validated as integers first and passed as a list to subprocess (no shell=True).
"""
from __future__ import annotations

import shutil
import subprocess
from typing import Optional

from .common import ROOT, BashBridgeError, InvalidInputError, get_logger, require_int
from .scheduler import Process

SCRIPTS = ROOT / "scripts"


def run_script(name: str, *args: object, timeout: int = 15) -> str:
    """Run scripts/<name> with bash and return stdout; raise BashBridgeError on failure."""
    script = SCRIPTS / name
    if not script.is_file():
        raise BashBridgeError(f"helper script not found: {script}")
    if shutil.which("bash") is None:
        raise BashBridgeError("bash is not installed or not on PATH")
    cmd = ["bash", str(script), *[str(a) for a in args]]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
    except subprocess.TimeoutExpired as exc:
        raise BashBridgeError(f"{name} timed out after {timeout}s") from exc
    except OSError as exc:
        raise BashBridgeError(f"could not start {name}: {exc}") from exc
    if proc.returncode != 0:
        detail = proc.stderr.strip() or "no error text"
        get_logger().error("Bash script %s failed (exit %d): %s", name, proc.returncode, detail)
        raise BashBridgeError(f"{name} failed with exit code {proc.returncode}: {detail}")
    get_logger().info("Bash script %s ok (%s)", name, " ".join(map(str, args)))
    return proc.stdout


# ---- sysinfo.sh -----------------------------------------------------------
def system_summary() -> dict[str, str]:
    info: dict[str, str] = {}
    for line in run_script("sysinfo.sh").splitlines():
        if "=" in line:
            key, _, value = line.partition("=")
            info[key.strip()] = value.strip()
    return info


# ---- proc_snapshot.sh -----------------------------------------------------
def parse_snapshot(text: str) -> list[dict[str, object]]:
    """Parse 'pid,nice,rss_kb,etimes_s,command' lines; malformed lines are skipped."""
    rows: list[dict[str, object]] = []
    for line in text.splitlines():
        parts = line.strip().split(",", 4)
        if len(parts) != 5:
            continue
        try:
            rows.append(
                {
                    "pid": int(parts[0]),
                    "nice": int(parts[1]),
                    "rss_kb": int(parts[2]),
                    "etimes": int(parts[3]),
                    "command": parts[4],
                }
            )
        except ValueError:
            continue
    return rows


def snapshot_to_processes(rows: list[dict[str, object]]) -> list[Process]:
    """Map live process facts onto scheduler inputs.

    arrival  : rank by age (oldest process arrives first, one tick apart)
    burst    : 1 unit per 20 MB resident memory, clamped to 1..20 (a stand-in for
               CPU demand - true burst times cannot be known in advance)
    priority : nice value -20..19 scaled to 0..7 (lower = more urgent)
    """
    if not rows:
        raise BashBridgeError("process snapshot is empty")
    ordered = sorted(rows, key=lambda r: (-int(r["etimes"]), int(r["pid"])))  # type: ignore[arg-type]
    procs = []
    for rank, row in enumerate(ordered):
        burst = max(1, min(20, 1 + int(row["rss_kb"]) // 20480))  # type: ignore[arg-type]
        prio = max(0, min(7, (int(row["nice"]) + 20) // 5))        # type: ignore[arg-type]
        procs.append(Process(f"{str(row['command'])[:10]}:{row['pid']}", rank, burst, prio))
    return procs


def live_processes(limit: int = 8) -> tuple[list[dict[str, object]], list[Process]]:
    limit = require_int(limit, "limit", 1, 50)
    rows = parse_snapshot(run_script("proc_snapshot.sh", limit))
    return rows, snapshot_to_processes(rows)


# ---- gen_refs.sh ----------------------------------------------------------
def generate_reference_string(seed: int, count: int, max_page: int) -> list[int]:
    seed = require_int(seed, "seed", 0, 2**31 - 1)
    count = require_int(count, "count", 1, 1000)
    max_page = require_int(max_page, "max_page", 0, 9999)
    out = run_script("gen_refs.sh", seed, count, max_page).split()
    try:
        return [int(x) for x in out]
    except ValueError as exc:
        raise BashBridgeError("gen_refs.sh produced non-numeric output") from exc


# ---- log_summary.sh -------------------------------------------------------
def log_summary(log_file: Optional[str] = None) -> str:
    return run_script("log_summary.sh", *( [log_file] if log_file else [] ))
