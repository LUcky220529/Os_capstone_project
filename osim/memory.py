"""Memory-management module.

1. Page replacement: FIFO, LRU and OPT (Belady's optimal) with step-by-step traces.
2. Contiguous allocation: first-fit, best-fit and worst-fit with fragmentation figures.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

from .common import InvalidInputError, get_logger, require_int, require_int_list, require_keys

MAX_FRAMES = 64
MAX_REFS = 1000
MAX_PAGE = 9999
PAGE_ALGORITHMS = ("FIFO", "LRU", "OPT")
ALLOC_STRATEGIES = ("first", "best", "worst")


# ==========================================================================
# Page replacement
# ==========================================================================
@dataclass
class PageStep:
    ref: int
    frames: tuple[Optional[int], ...]
    fault: bool
    evicted: Optional[int] = None


@dataclass
class PageResult:
    algorithm: str
    frame_count: int
    steps: list[PageStep] = field(default_factory=list)

    @property
    def faults(self) -> int:
        return sum(1 for s in self.steps if s.fault)

    @property
    def hits(self) -> int:
        return len(self.steps) - self.faults

    @property
    def fault_rate(self) -> float:
        return self.faults / len(self.steps)

    @property
    def hit_ratio(self) -> float:
        return self.hits / len(self.steps)


def parse_page_input(data: Any) -> tuple[list[int], int, dict[str, Any]]:
    """Return (reference string, frames, raw dict) from a JSON object."""
    require_keys(data, ["references"], "page data")
    refs = validate_references(data["references"])
    frames = require_int(data.get("frames", 3), "frames", 1, MAX_FRAMES)
    return refs, frames, data


def validate_references(refs: Any) -> list[int]:
    return require_int_list(refs, "references", 0, MAX_PAGE, 1, MAX_REFS)


def simulate_pages(algorithm: str, refs: list[int], frame_count: int) -> PageResult:
    algorithm = algorithm.upper()
    if algorithm not in PAGE_ALGORITHMS:
        raise InvalidInputError(f"unknown page algorithm {algorithm!r}; choose from {PAGE_ALGORITHMS}")
    refs = validate_references(refs)
    frame_count = require_int(frame_count, "frames", 1, MAX_FRAMES)

    slots: list[Optional[int]] = [None] * frame_count
    load_order: list[int] = []          # FIFO: pages in arrival order
    last_used: dict[int, int] = {}      # LRU: page -> index of last reference
    result = PageResult(algorithm, frame_count)

    for i, page in enumerate(refs):
        last_used[page] = i
        if page in slots:
            result.steps.append(PageStep(page, tuple(slots), False))
            continue
        evicted: Optional[int] = None
        if None in slots:
            slot = slots.index(None)
        else:
            if algorithm == "FIFO":
                evicted = load_order.pop(0)
            elif algorithm == "LRU":
                evicted = min(slots, key=lambda p: last_used[p])  # type: ignore[arg-type,index]
            else:  # OPT: evict the page used farthest in the future (or never)
                def next_use(p: int) -> float:
                    try:
                        return refs.index(p, i + 1)
                    except ValueError:
                        return float("inf")
                evicted = max((p for p in slots if p is not None), key=next_use)
            slot = slots.index(evicted)
        slots[slot] = page
        if algorithm == "FIFO":
            load_order.append(page)
        result.steps.append(PageStep(page, tuple(slots), True, evicted))

    get_logger().info(
        "Page replacement %s frames=%d refs=%d faults=%d",
        algorithm, frame_count, len(refs), result.faults,
    )
    return result


def fault_curve(refs: list[int], algorithm: str, frame_range: range) -> dict[int, int]:
    """Page faults for every frame count in *frame_range*."""
    return {f: simulate_pages(algorithm, refs, f).faults for f in frame_range}


def detect_belady(curve: dict[int, int]) -> list[tuple[int, int, int, int]]:
    """Return (frames_a, faults_a, frames_b, faults_b) where more frames gave MORE faults."""
    items = sorted(curve.items())
    return [(a, fa, b, fb) for (a, fa), (b, fb) in zip(items, items[1:]) if fb > fa]


# ==========================================================================
# Contiguous allocation
# ==========================================================================
@dataclass
class Placement:
    request: int
    size: int
    placed: bool
    hole_base: Optional[int] = None
    hole_size_before: Optional[int] = None


@dataclass
class AllocationResult:
    strategy: str
    placements: list[Placement]
    holes: list[tuple[int, int]]          # (base, size) of what is left

    @property
    def allocated(self) -> int:
        return sum(1 for p in self.placements if p.placed)

    @property
    def failed(self) -> int:
        return len(self.placements) - self.allocated

    @property
    def free_total(self) -> int:
        return sum(size for _, size in self.holes)

    @property
    def largest_hole(self) -> int:
        return max((size for _, size in self.holes), default=0)

    @property
    def external_fragmentation_failures(self) -> int:
        """Requests that failed although enough *total* memory was free."""
        free = self.free_total
        return sum(1 for p in self.placements if not p.placed and p.size <= free)


def parse_allocation_input(data: Any) -> tuple[list[int], list[int]]:
    require_keys(data, ["partitions", "requests"], "allocation data")
    parts = require_int_list(data["partitions"], "partitions", 1, 1_000_000, 1, 100)
    reqs = require_int_list(data["requests"], "requests", 1, 1_000_000, 1, 100)
    return parts, reqs


def allocate(strategy: str, partitions: list[int], requests: list[int]) -> AllocationResult:
    strategy = strategy.lower()
    if strategy not in ALLOC_STRATEGIES:
        raise InvalidInputError(f"unknown strategy {strategy!r}; choose from {ALLOC_STRATEGIES}")
    partitions = require_int_list(partitions, "partitions", 1, 1_000_000, 1, 100)
    requests = require_int_list(requests, "requests", 1, 1_000_000, 1, 100)

    holes: list[list[int]] = []
    base = 0
    for size in partitions:
        holes.append([base, size])
        base += size

    placements: list[Placement] = []
    for size in requests:
        candidates = [h for h in holes if h[1] >= size]
        if not candidates:
            placements.append(Placement(size, size, False))
            continue
        if strategy == "first":
            hole = candidates[0]
        elif strategy == "best":
            hole = min(candidates, key=lambda h: (h[1], h[0]))
        else:
            hole = max(candidates, key=lambda h: (h[1], -h[0]))
        placements.append(Placement(size, size, True, hole[0], hole[1]))
        hole[0] += size
        hole[1] -= size
        if hole[1] == 0:
            holes.remove(hole)

    result = AllocationResult(strategy, placements, [(h[0], h[1]) for h in holes])
    get_logger().info(
        "Allocation %s-fit: %d/%d placed, free=%d",
        strategy, result.allocated, len(requests), result.free_total,
    )
    return result
