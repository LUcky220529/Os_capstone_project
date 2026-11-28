"""Disk-scheduling module: FCFS, SSTF, SCAN, C-SCAN, LOOK, C-LOOK."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .common import InvalidInputError, get_logger, require_int, require_int_list, require_keys

MAX_CYLINDERS = 100_000
MAX_REQUESTS = 500
DISK_ALGORITHMS = ("FCFS", "SSTF", "SCAN", "C-SCAN", "LOOK", "C-LOOK")


@dataclass
class DiskResult:
    algorithm: str
    head: int
    path: list[int]            # every cylinder the head visits, in order
    service_order: list[int]   # the requests, in the order they are served
    total_movement: int

    @property
    def avg_seek(self) -> float:
        return self.total_movement / len(self.service_order)


def parse_disk_input(data: Any) -> dict[str, Any]:
    require_keys(data, ["requests"], "disk data")
    size = require_int(data.get("disk_size", 200), "disk_size", 2, MAX_CYLINDERS)
    head = require_int(data.get("head", 0), "head", 0, size - 1)
    reqs = require_int_list(data["requests"], "requests", 0, size - 1, 1, MAX_REQUESTS)
    direction = str(data.get("direction", "up")).lower()
    if direction not in ("up", "down"):
        raise InvalidInputError(f"direction must be 'up' or 'down', got {direction!r}")
    return {"disk_size": size, "head": head, "requests": reqs, "direction": direction}


def _total(path: list[int], skip_jump: tuple[int, int] | None = None) -> int:
    total = 0
    for a, b in zip(path, path[1:]):
        if skip_jump and (a, b) == skip_jump:
            continue
        total += abs(a - b)
    return total


def schedule(
    algorithm: str,
    requests: list[int],
    head: int,
    disk_size: int = 200,
    direction: str = "up",
    count_jump: bool = True,
) -> DiskResult:
    """Compute head movement. *count_jump* decides whether the C-SCAN/C-LOOK
    return seek is included in the total (documented in the README)."""
    algorithm = algorithm.upper()
    if algorithm not in DISK_ALGORITHMS:
        raise InvalidInputError(f"unknown disk algorithm {algorithm!r}; choose from {DISK_ALGORITHMS}")
    disk_size = require_int(disk_size, "disk_size", 2, MAX_CYLINDERS)
    head = require_int(head, "head", 0, disk_size - 1)
    requests = require_int_list(requests, "requests", 0, disk_size - 1, 1, MAX_REQUESTS)
    if direction not in ("up", "down"):
        raise InvalidInputError(f"direction must be 'up' or 'down', got {direction!r}")

    end = disk_size - 1
    if direction == "up":
        upper = sorted(r for r in requests if r >= head)
        lower = sorted((r for r in requests if r < head), reverse=True)
    else:
        lower = sorted((r for r in requests if r <= head), reverse=True)
        upper = sorted(r for r in requests if r > head)

    path = [head]
    order: list[int]
    jump: tuple[int, int] | None = None

    if algorithm == "FCFS":
        order = list(requests)
        path += order
    elif algorithm == "SSTF":
        pending, pos, order = list(requests), head, []
        while pending:
            nxt = min(pending, key=lambda r: (abs(r - pos), r))
            pending.remove(nxt)
            order.append(nxt)
            pos = nxt
        path += order
    elif algorithm == "SCAN":
        if direction == "up":
            order = upper + lower
            path += upper + [end] + lower
        else:
            order = lower + upper
            path += lower + [0] + upper
    elif algorithm == "LOOK":
        if direction == "up":
            order = upper + lower
            path += order
        else:
            order = lower + upper
            path += order
    elif algorithm == "C-SCAN":
        if direction == "up":
            wrapped = sorted(lower)               # ascending after the jump
            order = upper + wrapped
            path += upper + [end, 0] + wrapped
            jump = (end, 0)
        else:
            wrapped = sorted(upper, reverse=True)  # descending after the jump
            order = lower + wrapped
            path += lower + [0, end] + wrapped
            jump = (0, end)
    else:  # C-LOOK
        if direction == "up":
            wrapped = sorted(lower)
            order = upper + wrapped
            path += order
            jump = (upper[-1], wrapped[0]) if upper and wrapped else None
        else:
            wrapped = sorted(upper, reverse=True)
            order = lower + wrapped
            path += order
            jump = (lower[-1], wrapped[0]) if lower and wrapped else None

    total = _total(path, None if count_jump else jump)
    get_logger().info("Disk %s head=%d dir=%s total=%d", algorithm, head, direction, total)
    return DiskResult(algorithm, head, path, order, total)


def run_all(requests: list[int], head: int, disk_size: int = 200,
            direction: str = "up", count_jump: bool = True) -> list[DiskResult]:
    return [schedule(a, requests, head, disk_size, direction, count_jump) for a in DISK_ALGORITHMS]
