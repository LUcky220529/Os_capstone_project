"""Deadlock module: Banker's algorithm (avoidance) and deadlock detection."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

from .common import InvalidInputError, get_logger, require_int, require_int_list, require_keys

MAX_PROC = 50
MAX_RES = 10
MAX_UNITS = 10_000


def _matrix(raw: Any, name: str, rows: int, cols: int) -> list[list[int]]:
    if not isinstance(raw, list) or len(raw) != rows:
        raise InvalidInputError(f"{name} must have {rows} rows")
    out = []
    for r, row in enumerate(raw):
        vec = require_int_list(row, f"{name}[{r}]", 0, MAX_UNITS, cols, cols)
        out.append(vec)
    return out


@dataclass
class BankerState:
    processes: list[str]
    resources: list[str]
    available: list[int]
    maximum: list[list[int]]
    allocation: list[list[int]]

    @property
    def need(self) -> list[list[int]]:
        return [[m - a for m, a in zip(mr, ar)] for mr, ar in zip(self.maximum, self.allocation)]

    @property
    def total(self) -> list[int]:
        return [
            self.available[j] + sum(row[j] for row in self.allocation)
            for j in range(len(self.resources))
        ]

    @classmethod
    def from_dict(cls, data: Any) -> "BankerState":
        require_keys(data, ["available", "max", "allocation"], "banker data")
        available = require_int_list(data["available"], "available", 0, MAX_UNITS, 1, MAX_RES)
        n_res = len(available)
        resources = data.get("resources") or [chr(ord("A") + j) for j in range(n_res)]
        if len(resources) != n_res:
            raise InvalidInputError("resources names must match the length of 'available'")
        if not isinstance(data["max"], list) or not data["max"]:
            raise InvalidInputError("max must be a non-empty matrix")
        n_proc = len(data["max"])
        if n_proc > MAX_PROC:
            raise InvalidInputError(f"too many processes ({n_proc}); the limit is {MAX_PROC}")
        maximum = _matrix(data["max"], "max", n_proc, n_res)
        allocation = _matrix(data["allocation"], "allocation", n_proc, n_res)
        processes = data.get("processes") or [f"P{i}" for i in range(n_proc)]
        if len(processes) != n_proc or len(set(map(str, processes))) != n_proc:
            raise InvalidInputError("process names must be unique and match the matrix rows")
        for i in range(n_proc):
            for j in range(n_res):
                if allocation[i][j] > maximum[i][j]:
                    raise InvalidInputError(
                        f"{processes[i]} holds more of {resources[j]} "
                        f"({allocation[i][j]}) than its maximum claim ({maximum[i][j]})"
                    )
        return cls(list(map(str, processes)), list(map(str, resources)), available, maximum, allocation)

    def copy(self) -> "BankerState":
        return BankerState(
            list(self.processes), list(self.resources), list(self.available),
            [r[:] for r in self.maximum], [r[:] for r in self.allocation],
        )


@dataclass
class SafetyStep:
    pid: str
    need: list[int]
    work_before: list[int]
    work_after: list[int]


@dataclass
class SafetyResult:
    safe: bool
    sequence: list[str]
    steps: list[SafetyStep] = field(default_factory=list)
    stuck: list[str] = field(default_factory=list)


def safety_check(state: BankerState) -> SafetyResult:
    """Banker's safety algorithm; scans processes in order until no progress."""
    need = state.need
    work = state.available[:]
    n = len(state.processes)
    finished = [False] * n
    result = SafetyResult(True, [])
    progress = True
    while progress:
        progress = False
        for i in range(n):
            if not finished[i] and all(need[i][j] <= work[j] for j in range(len(work))):
                before = work[:]
                work = [work[j] + state.allocation[i][j] for j in range(len(work))]
                finished[i] = True
                progress = True
                result.sequence.append(state.processes[i])
                result.steps.append(SafetyStep(state.processes[i], need[i][:], before, work[:]))
    if not all(finished):
        result.safe = False
        result.stuck = [state.processes[i] for i in range(n) if not finished[i]]
    get_logger().info("Safety check: safe=%s sequence=%s", result.safe, result.sequence)
    return result


@dataclass
class RequestResult:
    status: str            # GRANTED | DENIED_UNSAFE | WAIT_RESOURCES
    message: str
    sequence: list[str] = field(default_factory=list)
    new_state: Optional[BankerState] = None

    @property
    def granted(self) -> bool:
        return self.status == "GRANTED"


def request_resources(state: BankerState, pid: str, request: list[int]) -> RequestResult:
    """Resource-request algorithm: validate, pretend to allocate, run safety check."""
    if pid not in state.processes:
        raise InvalidInputError(f"unknown process {pid!r}; known: {', '.join(state.processes)}")
    i = state.processes.index(pid)
    n_res = len(state.resources)
    request = require_int_list(request, "request", 0, MAX_UNITS, n_res, n_res)
    need = state.need[i]
    if any(request[j] > need[j] for j in range(n_res)):
        raise InvalidInputError(
            f"{pid} requested {request} which exceeds its remaining need {need} "
            "(process has exceeded its declared maximum claim)"
        )
    if any(request[j] > state.available[j] for j in range(n_res)):
        msg = f"{pid} must wait: request {request} exceeds available {state.available}"
        get_logger().info("Request %s %s -> WAIT", pid, request)
        return RequestResult("WAIT_RESOURCES", msg)
    trial = state.copy()
    for j in range(n_res):
        trial.available[j] -= request[j]
        trial.allocation[i][j] += request[j]
    check = safety_check(trial)
    if check.safe:
        get_logger().info("Request %s %s -> GRANTED", pid, request)
        return RequestResult(
            "GRANTED",
            f"{pid} request {request} can be granted; safe sequence {' -> '.join(check.sequence)}",
            check.sequence, trial,
        )
    get_logger().warning("Request %s %s -> DENIED (unsafe)", pid, request)
    return RequestResult(
        "DENIED_UNSAFE",
        f"{pid} request {request} DENIED: granting it would leave the system in an unsafe state",
    )


# ==========================================================================
# Deadlock detection (resource-allocation matrices, no maximum claims)
# ==========================================================================
@dataclass
class DetectionResult:
    deadlocked: list[str]
    sequence: list[str]

    @property
    def has_deadlock(self) -> bool:
        return bool(self.deadlocked)


def detect_deadlock(
    available: list[int],
    allocation: list[list[int]],
    request: list[list[int]],
    processes: Optional[list[str]] = None,
) -> DetectionResult:
    n = len(allocation)
    m = len(available)
    available = require_int_list(available, "available", 0, MAX_UNITS, 1, MAX_RES)
    allocation = _matrix(allocation, "allocation", n, m)
    request = _matrix(request, "request", n, m)
    names = processes or [f"P{i}" for i in range(n)]
    work = available[:]
    finished = [all(v == 0 for v in allocation[i]) for i in range(n)]  # holds nothing -> cannot block others
    sequence: list[str] = []
    progress = True
    while progress:
        progress = False
        for i in range(n):
            if not finished[i] and all(request[i][j] <= work[j] for j in range(m)):
                work = [work[j] + allocation[i][j] for j in range(m)]
                finished[i] = True
                sequence.append(names[i])
                progress = True
    deadlocked = [names[i] for i in range(n) if not finished[i]]
    get_logger().info("Deadlock detection: deadlocked=%s", deadlocked)
    return DetectionResult(deadlocked, sequence)
