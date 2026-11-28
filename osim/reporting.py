"""Plain-text rendering: tables, Gantt strips and per-module reports."""
from __future__ import annotations

from typing import Iterable, Sequence

from .deadlock import BankerState, DetectionResult, RequestResult, SafetyResult
from .disk import DiskResult
from .memory import AllocationResult, PageResult
from .scheduler import ScheduleResult


def fmt(value: object) -> str:
    return f"{value:.2f}" if isinstance(value, float) else str(value)


def format_table(headers: Sequence[str], rows: Iterable[Sequence[object]], title: str | None = None) -> str:
    body = [[fmt(c) for c in r] for r in rows]
    head = [str(h) for h in headers]
    widths = [max(len(head[i]), *(len(r[i]) for r in body)) if body else len(head[i]) for i in range(len(head))]
    sep = "+" + "+".join("-" * (w + 2) for w in widths) + "+"

    def line(cells: Sequence[str]) -> str:
        return "| " + " | ".join(c.ljust(w) for c, w in zip(cells, widths)) + " |"

    out = []
    if title:
        out.append(title)
    out += [sep, line(head), sep, *[line(r) for r in body], sep]
    return "\n".join(out)


def gantt_text(gantt: list[tuple[str, int, int]]) -> str:
    top, times, pos = "|", "", 0
    for pid, start, end in gantt:
        width = max(len(pid) + 2, len(str(start)) + 1)
        times = times.ljust(pos) + str(start)
        top += pid.center(width) + "|"
        pos += width + 1
    times = times.ljust(pos) + str(gantt[-1][2])
    return top + "\n" + times


# --------------------------------------------------------------------------
# Scheduling
# --------------------------------------------------------------------------
def schedule_detail(result: ScheduleResult) -> str:
    rows = [
        (pid, m["arrival"], m["burst"], m["completion"], m["turnaround"], m["waiting"], m["response"])
        for pid, m in result.per_process.items()
    ]
    table = format_table(
        ["PID", "Arrival", "Burst", "Completion", "Turnaround", "Waiting", "Response"],
        rows,
        title=f"=== {result.algorithm} ===",
    )
    summary = (
        f"Avg waiting={result.avg_waiting:.2f}  Avg turnaround={result.avg_turnaround:.2f}  "
        f"Avg response={result.avg_response:.2f}  CPU util={result.cpu_utilization:.1f}%  "
        f"Context switches={result.context_switches}"
    )
    return f"{table}\nGantt:\n{gantt_text(result.gantt)}\n{summary}"


def schedule_comparison(results: list[ScheduleResult]) -> str:
    rows = [
        (r.algorithm, r.avg_waiting, r.avg_turnaround, r.avg_response,
         r.cpu_utilization, r.throughput, r.context_switches)
        for r in results
    ]
    return format_table(
        ["Algorithm", "Avg Wait", "Avg TAT", "Avg Resp", "CPU %", "Throughput", "Ctx Sw"],
        rows,
        title="Scheduling comparison (same workload)",
    )


# --------------------------------------------------------------------------
# Memory
# --------------------------------------------------------------------------
def page_detail(result: PageResult) -> str:
    rows = []
    for step in result.steps:
        frames = " ".join("-" if f is None else str(f) for f in step.frames)
        rows.append((step.ref, frames, "FAULT" if step.fault else "hit",
                     "" if step.evicted is None else step.evicted))
    table = format_table(["Ref", "Frames", "Result", "Evicted"], rows,
                         title=f"=== {result.algorithm}, {result.frame_count} frames ===")
    return (f"{table}\nFaults={result.faults}  Hits={result.hits}  "
            f"Fault rate={result.fault_rate:.1%}  Hit ratio={result.hit_ratio:.1%}")


def page_comparison(results: list[PageResult]) -> str:
    rows = [(r.algorithm, r.frame_count, len(r.steps), r.faults, r.hits,
             f"{r.fault_rate:.1%}", f"{r.hit_ratio:.1%}") for r in results]
    return format_table(["Algorithm", "Frames", "Refs", "Faults", "Hits", "Fault rate", "Hit ratio"],
                        rows, title="Page replacement comparison")


def allocation_detail(result: AllocationResult) -> str:
    rows = []
    for p in result.placements:
        if p.placed:
            rows.append((p.size, f"hole @{p.hole_base} (size {p.hole_size_before})", "placed"))
        else:
            rows.append((p.size, "-", "NOT ALLOCATED"))
    table = format_table(["Request", "Placed in", "Status"], rows,
                         title=f"=== {result.strategy.capitalize()}-fit ===")
    holes = ", ".join(f"@{b}:{s}" for b, s in result.holes) or "none"
    return (f"{table}\nRemaining holes: {holes}\nFree total={result.free_total}  "
            f"Largest hole={result.largest_hole}  Failed={result.failed}  "
            f"Failures due to fragmentation={result.external_fragmentation_failures}")


# --------------------------------------------------------------------------
# Deadlock
# --------------------------------------------------------------------------
def banker_state_text(state: BankerState) -> str:
    n = state.need
    rows = [
        (p, " ".join(map(str, state.allocation[i])), " ".join(map(str, state.maximum[i])),
         " ".join(map(str, n[i])))
        for i, p in enumerate(state.processes)
    ]
    table = format_table(["Process", "Allocation", "Max", "Need"], rows,
                         title=f"Resources {' '.join(state.resources)}")
    return (f"{table}\nAvailable: {' '.join(map(str, state.available))}   "
            f"Total: {' '.join(map(str, state.total))}")


def safety_text(result: SafetyResult) -> str:
    rows = [(s.pid, s.need, s.work_before, s.work_after) for s in result.steps]
    table = format_table(["Run", "Need", "Work before", "Work after"], rows) if rows else "(no process can run)"
    if result.safe:
        verdict = "SAFE state. Safe sequence: " + " -> ".join(result.sequence)
    else:
        verdict = "UNSAFE state. Cannot finish: " + ", ".join(result.stuck)
    return f"{table}\n{verdict}"


def request_text(pid: str, request: list[int], result: RequestResult) -> str:
    return f"Request {pid} {request}: {result.status} - {result.message}"


def detection_text(name: str, result: DetectionResult) -> str:
    if result.has_deadlock:
        return f"{name}: DEADLOCK among {', '.join(result.deadlocked)}"
    return f"{name}: no deadlock; completion order {' -> '.join(result.sequence)}"


# --------------------------------------------------------------------------
# Disk
# --------------------------------------------------------------------------
def disk_comparison(results: list[DiskResult]) -> str:
    rows = [(r.algorithm, r.total_movement, r.avg_seek, " ".join(map(str, r.service_order)))
            for r in results]
    return format_table(["Algorithm", "Total movement", "Avg/request", "Service order"], rows,
                        title="Disk scheduling comparison")
