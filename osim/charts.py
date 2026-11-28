"""Matplotlib figures (headless 'Agg' backend). Every chart has a title, labelled
axes with units, and a legend wherever more than one series is drawn."""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from .deadlock import SafetyResult  # noqa: E402
from .disk import DiskResult  # noqa: E402
from .memory import AllocationResult  # noqa: E402
from .scheduler import IDLE, ScheduleResult  # noqa: E402

# Okabe-Ito colour-blind-safe palette
PALETTE = ["#0072B2", "#E69F00", "#009E73", "#D55E00", "#CC79A7", "#56B4E9", "#F0E442", "#000000"]
GREY = "#bdbdbd"


def _save(fig, path: Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def _text_colour(hex_colour: str) -> str:
    """Black on light fills, white on dark fills (WCAG-style luminance test)."""
    r, g, b = (int(hex_colour[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return "black" if 0.299 * r + 0.587 * g + 0.114 * b > 0.55 else "white"


def gantt_chart(results: list[ScheduleResult], path: Path) -> Path:
    pids = sorted({p for r in results for p, _, _ in r.gantt if p != IDLE})
    colour = {pid: PALETTE[i % len(PALETTE)] for i, pid in enumerate(pids)}
    fig, axes = plt.subplots(len(results), 1, figsize=(10, 1.3 * len(results) + 1), sharex=True)
    for ax, res in zip(axes, results):
        for pid, start, end in res.gantt:
            ax.barh(0, end - start, left=start, height=0.6,
                    color=GREY if pid == IDLE else colour[pid], edgecolor="white")
            if pid != IDLE and end - start >= 1:
                ax.text((start + end) / 2, 0, pid, ha="center", va="center", fontsize=7,
                        color=_text_colour(colour[pid]))
        ax.set_yticks([])
        ax.set_ylabel(res.algorithm, rotation=0, ha="right", va="center", fontsize=9)
        ax.set_xlim(0, max(r.makespan for r in results))
    axes[-1].set_xlabel("Time (time units)")
    axes[0].set_title("CPU scheduling Gantt charts (same workload)")
    return _save(fig, path)


def scheduling_metrics_chart(results: list[ScheduleResult], path: Path) -> Path:
    names = [r.algorithm for r in results]
    series = [
        ("Avg waiting time", [r.avg_waiting for r in results]),
        ("Avg turnaround time", [r.avg_turnaround for r in results]),
        ("Avg response time", [r.avg_response for r in results]),
    ]
    fig, ax = plt.subplots(figsize=(10, 4.8))
    width = 0.26
    for k, (label, values) in enumerate(series):
        xs = [i + (k - 1) * width for i in range(len(names))]
        bars = ax.bar(xs, values, width, label=label, color=PALETTE[k])
        for b, v in zip(bars, values):
            ax.text(b.get_x() + b.get_width() / 2, v + 0.15, f"{v:.1f}", ha="center", fontsize=7)
    ax.set_xticks(range(len(names)))
    ax.set_xticklabels(names)
    ax.set_ylabel("Time units (lower is better)")
    ax.set_xlabel("Scheduling algorithm")
    ax.set_title("Average waiting, turnaround and response time by algorithm")
    ax.legend()
    ax.grid(axis="y", alpha=0.3)
    return _save(fig, path)


def page_fault_chart(curves: dict[str, dict[int, int]], path: Path, title: str) -> Path:
    fig, ax = plt.subplots(figsize=(8, 4.6))
    markers = ["o", "s", "^"]
    for k, (algo, curve) in enumerate(curves.items()):
        xs = sorted(curve)
        ax.plot(xs, [curve[x] for x in xs], marker=markers[k % 3], color=PALETTE[k], label=algo)
    ax.set_xlabel("Number of frames")
    ax.set_ylabel("Page faults")
    ax.set_title(title)
    ax.legend()
    ax.grid(alpha=0.3)
    ax.xaxis.get_major_locator().set_params(integer=True)
    return _save(fig, path)


def allocation_chart(results: list[AllocationResult], path: Path) -> Path:
    names = [f"{r.strategy.capitalize()}-fit" for r in results]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 4.2))
    a1.bar(names, [r.allocated for r in results], color=PALETTE[2], label="Allocated")
    a1.bar(names, [r.failed for r in results], bottom=[r.allocated for r in results],
           color=PALETTE[3], label="Failed")
    a1.set_ylabel("Number of requests")
    a1.set_xlabel("Placement strategy")
    a1.set_title("Requests placed vs failed")
    a1.legend()
    a2.bar(names, [r.free_total for r in results], color=PALETTE[0], label="Total free")
    a2.bar(names, [r.largest_hole for r in results], color=PALETTE[1], width=0.45, label="Largest hole")
    a2.set_ylabel("Memory remaining (KB)")
    a2.set_xlabel("Placement strategy")
    a2.set_title("Free memory vs largest contiguous hole")
    a2.legend()
    return _save(fig, path)


def disk_chart(results: list[DiskResult], path: Path) -> Path:
    fig, ax = plt.subplots(figsize=(8, 4.6))
    names = [r.algorithm for r in results]
    totals = [r.total_movement for r in results]
    bars = ax.bar(names, totals, color=PALETTE[0])
    for b, v in zip(bars, totals):
        ax.text(b.get_x() + b.get_width() / 2, v + 6, str(v), ha="center", fontsize=9)
    ax.set_ylabel("Total head movement (cylinders)")
    ax.set_xlabel("Disk scheduling algorithm")
    ax.set_title("Total head movement per algorithm (lower is better)")
    ax.grid(axis="y", alpha=0.3)
    return _save(fig, path)


def disk_paths_chart(results: list[DiskResult], path: Path) -> Path:
    """Small multiples: one panel per algorithm so overlapping paths stay readable."""
    cols = 3
    rows = (len(results) + cols - 1) // cols
    fig, axes = plt.subplots(rows, cols, figsize=(11, 3.2 * rows), sharey=True)
    flat = list(axes.flat)
    hi = max(max(r.path) for r in results)
    for k, (ax, r) in enumerate(zip(flat, results)):
        ax.plot(range(len(r.path)), r.path, marker="o", ms=4, lw=1.4, color=PALETTE[k % len(PALETTE)])
        ax.set_title(f"{r.algorithm} ({r.total_movement} cylinders)", fontsize=10)
        ax.set_ylim(-8, hi + 8)
        ax.grid(alpha=0.3)
        if k % cols == 0:
            ax.set_ylabel("Cylinder number")
        if k >= len(results) - cols:
            ax.set_xlabel("Seek step")
    for ax in flat[len(results):]:
        ax.axis("off")
    fig.suptitle("Head position over time (start = initial head position)")
    return _save(fig, path)


def banker_chart(result: SafetyResult, resources: list[str], available: list[int], path: Path) -> Path:
    fig, ax = plt.subplots(figsize=(8, 4.4))
    labels = ["Start"] + [f"after {s.pid}" for s in result.steps]
    for j, res in enumerate(resources):
        values = [available[j]] + [s.work_after[j] for s in result.steps]
        ax.plot(labels, values, marker="o", color=PALETTE[j], label=f"Resource {res}")
    ax.set_xlabel("Process completed in the safe sequence")
    ax.set_ylabel("Units available (work vector)")
    ax.set_title("Banker's safety check: resources available as processes finish")
    ax.legend()
    ax.grid(alpha=0.3)
    return _save(fig, path)
