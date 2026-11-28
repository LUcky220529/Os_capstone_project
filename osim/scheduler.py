"""CPU scheduling module.

Algorithms: FCFS, SJF (non-preemptive), SRTF (preemptive SJF),
Priority (non-preemptive and preemptive; lower number = higher priority),
and Round Robin.

Every algorithm produces a Gantt timeline from which the same metrics are
derived by one shared function, so comparisons between algorithms are fair.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Any, Callable

from .common import InvalidInputError, get_logger, require_int, require_keys

IDLE = "IDLE"
MAX_PROCESSES = 200
MAX_TIME = 10_000
MAX_BURST = 1_000


@dataclass(frozen=True)
class Process:
    pid: str
    arrival: int
    burst: int
    priority: int = 0


@dataclass
class ScheduleResult:
    algorithm: str
    gantt: list[tuple[str, int, int]]
    per_process: dict[str, dict[str, int]] = field(default_factory=dict)

    # ---- aggregate metrics -------------------------------------------------
    def _avg(self, key: str) -> float:
        values = [m[key] for m in self.per_process.values()]
        return sum(values) / len(values)

    @property
    def avg_waiting(self) -> float:
        return self._avg("waiting")

    @property
    def avg_turnaround(self) -> float:
        return self._avg("turnaround")

    @property
    def avg_response(self) -> float:
        return self._avg("response")

    @property
    def makespan(self) -> int:
        return self.gantt[-1][2]

    @property
    def cpu_utilization(self) -> float:
        busy = sum(e - s for p, s, e in self.gantt if p != IDLE)
        return 100.0 * busy / self.makespan

    @property
    def throughput(self) -> float:
        return len(self.per_process) / self.makespan

    @property
    def context_switches(self) -> int:
        order = [p for p, _, _ in self.gantt if p != IDLE]
        return sum(1 for a, b in zip(order, order[1:]) if a != b)


# --------------------------------------------------------------------------
# Input handling
# --------------------------------------------------------------------------
def parse_processes(rows: Any) -> list[Process]:
    """Validate raw JSON rows and convert them into Process objects."""
    if not isinstance(rows, list) or not rows:
        raise InvalidInputError("processes must be a non-empty list")
    if len(rows) > MAX_PROCESSES:
        raise InvalidInputError(f"too many processes ({len(rows)}); the limit is {MAX_PROCESSES}")
    seen: set[str] = set()
    out: list[Process] = []
    for index, row in enumerate(rows, start=1):
        require_keys(row, ["pid", "arrival", "burst"], f"process #{index}")
        pid = str(row["pid"]).strip()
        if not pid:
            raise InvalidInputError(f"process #{index}: pid must not be empty")
        if pid in seen:
            raise InvalidInputError(f"duplicate pid {pid!r}")
        seen.add(pid)
        out.append(
            Process(
                pid,
                require_int(row["arrival"], f"{pid}.arrival", 0, MAX_TIME),
                require_int(row["burst"], f"{pid}.burst", 1, MAX_BURST),
                require_int(row.get("priority", 0), f"{pid}.priority", 0, 99),
            )
        )
    return out


def parse_workload(data: Any) -> tuple[list[Process], int]:
    """Accept either a bare list of processes or {"quantum": q, "processes": [...]}."""
    if isinstance(data, list):
        return parse_processes(data), 3
    require_keys(data, ["processes"], "workload")
    quantum = require_int(data.get("quantum", 3), "quantum", 1, MAX_BURST)
    return parse_processes(data["processes"]), quantum


# --------------------------------------------------------------------------
# Timeline -> metrics
# --------------------------------------------------------------------------
def _merge(timeline: list[tuple[str, int, int]]) -> list[tuple[str, int, int]]:
    merged: list[tuple[str, int, int]] = []
    for pid, start, end in timeline:
        if end <= start:
            continue
        if merged and merged[-1][0] == pid and merged[-1][2] == start:
            merged[-1] = (pid, merged[-1][1], end)
        else:
            merged.append((pid, start, end))
    return merged


def _finalize(name: str, procs: list[Process], timeline: list[tuple[str, int, int]]) -> ScheduleResult:
    gantt = _merge(timeline)
    first_start: dict[str, int] = {}
    completion: dict[str, int] = {}
    for pid, start, end in gantt:
        if pid == IDLE:
            continue
        first_start.setdefault(pid, start)
        completion[pid] = end
    metrics: dict[str, dict[str, int]] = {}
    for p in procs:
        turnaround = completion[p.pid] - p.arrival
        metrics[p.pid] = {
            "arrival": p.arrival,
            "burst": p.burst,
            "priority": p.priority,
            "completion": completion[p.pid],
            "turnaround": turnaround,
            "waiting": turnaround - p.burst,
            "response": first_start[p.pid] - p.arrival,
        }
    get_logger().info("Scheduling %s finished: makespan=%d", name, gantt[-1][2])
    return ScheduleResult(name, gantt, metrics)


# --------------------------------------------------------------------------
# Algorithms
# --------------------------------------------------------------------------
def fcfs(procs: list[Process]) -> ScheduleResult:
    order = sorted(enumerate(procs), key=lambda ip: (ip[1].arrival, ip[0]))
    t, timeline = 0, []
    for _, p in order:
        if t < p.arrival:
            timeline.append((IDLE, t, p.arrival))
            t = p.arrival
        timeline.append((p.pid, t, t + p.burst))
        t += p.burst
    return _finalize("FCFS", procs, timeline)


def _non_preemptive(name: str, procs: list[Process], key: Callable[[Process], int]) -> ScheduleResult:
    index = {p.pid: i for i, p in enumerate(procs)}
    pending = list(procs)
    t, timeline = 0, []
    while pending:
        ready = [p for p in pending if p.arrival <= t]
        if not ready:
            nxt = min(p.arrival for p in pending)
            timeline.append((IDLE, t, nxt))
            t = nxt
            continue
        chosen = min(ready, key=lambda p: (key(p), p.arrival, index[p.pid]))
        timeline.append((chosen.pid, t, t + chosen.burst))
        t += chosen.burst
        pending.remove(chosen)
    return _finalize(name, procs, timeline)


def sjf(procs: list[Process]) -> ScheduleResult:
    return _non_preemptive("SJF", procs, lambda p: p.burst)


def priority_np(procs: list[Process]) -> ScheduleResult:
    return _non_preemptive("Priority (NP)", procs, lambda p: p.priority)


def _preemptive(
    name: str, procs: list[Process], key: Callable[[Process, int], int]
) -> ScheduleResult:
    """Event-driven preemptive scheduler; re-decides at every arrival."""
    index = {p.pid: i for i, p in enumerate(procs)}
    remaining = {p.pid: p.burst for p in procs}
    t, timeline = 0, []
    while any(remaining.values()):
        ready = [p for p in procs if p.arrival <= t and remaining[p.pid] > 0]
        if not ready:
            nxt = min(p.arrival for p in procs if remaining[p.pid] > 0)
            timeline.append((IDLE, t, nxt))
            t = nxt
            continue
        chosen = min(ready, key=lambda p: (key(p, remaining[p.pid]), p.arrival, index[p.pid]))
        future = [p.arrival for p in procs if p.arrival > t]
        run = remaining[chosen.pid]
        if future:
            run = min(run, min(future) - t)
        timeline.append((chosen.pid, t, t + run))
        remaining[chosen.pid] -= run
        t += run
    return _finalize(name, procs, timeline)


def srtf(procs: list[Process]) -> ScheduleResult:
    return _preemptive("SRTF", procs, lambda p, rem: rem)


def priority_p(procs: list[Process]) -> ScheduleResult:
    return _preemptive("Priority (P)", procs, lambda p, rem: p.priority)


def round_robin(procs: list[Process], quantum: int) -> ScheduleResult:
    quantum = require_int(quantum, "quantum", 1, MAX_BURST)
    order = sorted(enumerate(procs), key=lambda ip: (ip[1].arrival, ip[0]))
    arrivals = [p for _, p in order]
    remaining = {p.pid: p.burst for p in procs}
    queue: deque[Process] = deque()
    t, i, timeline = 0, 0, []
    while queue or i < len(arrivals):
        if not queue:  # CPU idle until the next arrival
            nxt = arrivals[i].arrival
            if nxt > t:
                timeline.append((IDLE, t, nxt))
                t = nxt
        while i < len(arrivals) and arrivals[i].arrival <= t:
            queue.append(arrivals[i])
            i += 1
        if not queue:
            continue
        current = queue.popleft()
        run = min(quantum, remaining[current.pid])
        timeline.append((current.pid, t, t + run))
        t += run
        remaining[current.pid] -= run
        # arrivals during the slice join the queue *before* the preempted process
        while i < len(arrivals) and arrivals[i].arrival <= t:
            queue.append(arrivals[i])
            i += 1
        if remaining[current.pid] > 0:
            queue.append(current)
    return _finalize(f"RR (q={quantum})", procs, timeline)


ALGORITHMS = ("FCFS", "SJF", "SRTF", "Priority (NP)", "Priority (P)", "RR")


def run_all(procs: list[Process], quantum: int = 3) -> list[ScheduleResult]:
    """Run every algorithm on the same workload."""
    return [
        fcfs(procs),
        sjf(procs),
        srtf(procs),
        priority_np(procs),
        priority_p(procs),
        round_robin(procs, quantum),
    ]
