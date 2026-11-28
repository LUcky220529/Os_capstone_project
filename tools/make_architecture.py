#!/usr/bin/env python3
"""Draw docs/architecture.png (module and data-flow diagram) with matplotlib."""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "docs" / "architecture.png"
BLUE, ORANGE, GREEN, GREY = "#D6E8F5", "#FBE5C8", "#D5EEDF", "#EEEEEE"


def box(ax, x, y, w, h, text, fc, fs=9, bold=False):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.1",
                                fc=fc, ec="#444444", lw=1))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs,
            fontweight="bold" if bold else "normal", linespacing=1.35)


def arrow(ax, a, b, both=False):
    ax.annotate("", xy=b, xytext=a,
                arrowprops=dict(arrowstyle="<|-|>" if both else "-|>", color="#333333", lw=1.2,
                                shrinkA=0, shrinkB=0))


def main() -> None:
    fig, ax = plt.subplots(figsize=(11, 7.2))
    ax.set_xlim(0, 11)
    ax.set_ylim(0, 7.3)
    ax.axis("off")

    # user and entry point
    box(ax, 4.2, 6.5, 2.6, 0.6, "User  (run.sh / terminal)", GREY, bold=True)
    box(ax, 3.6, 5.1, 3.8, 1.0, "main.py\nmenu + sub-commands + input validation", ORANGE, bold=True)
    box(ax, 0.2, 5.1, 2.9, 1.0, "bashbridge.py  <->  scripts/\nsysinfo  proc_snapshot\ngen_refs  log_summary", GREY, fs=8.5)
    box(ax, 7.9, 5.1, 2.9, 1.0, "data/*.json\ncommon datasets\n(+ data/invalid/)", GREY, fs=8.5)
    arrow(ax, (5.5, 6.5), (5.5, 6.1))
    box(ax, 7.9, 6.45, 2.9, 0.7, "logs/activity.log\n(written by every module)", GREEN, fs=8.5)
    arrow(ax, (7.2, 6.1), (8.5, 6.45))
    arrow(ax, (3.1, 5.6), (3.6, 5.6), both=True)
    arrow(ax, (7.4, 5.6), (7.9, 5.6), both=True)

    # core modules
    mods = [
        ("scheduler.py", "FCFS  SJF  SRTF\nPriority  Round Robin"),
        ("memory.py", "FIFO  LRU  OPT\nfirst / best / worst fit"),
        ("deadlock.py", "Banker's algorithm\nrequest + detection"),
        ("disk.py", "FCFS  SSTF  SCAN\nC-SCAN  LOOK  C-LOOK"),
    ]
    for i, (name, algos) in enumerate(mods):
        x = 0.2 + i * 2.7
        box(ax, x, 3.35, 2.45, 1.2, f"{name}\n{algos}", BLUE, fs=8.5)
        arrow(ax, (5.5, 5.1), (x + 1.225, 4.55))
        arrow(ax, (x + 1.225, 3.35), (x + 1.225, 3.1))

    # result objects bar and log
    box(ax, 0.2, 2.65, 10.6, 0.45, "Result objects (dataclasses: schedules, page traces, safety results, head paths)", GREY, fs=8.5)

    # renderers
    box(ax, 0.2, 1.45, 3.3, 0.8, "analysis.py\nruns all modules on common data", ORANGE, fs=8.5)
    box(ax, 3.9, 1.45, 3.1, 0.8, "charts.py (matplotlib)\nlabelled PNG figures", ORANGE, fs=8.5)
    box(ax, 7.4, 1.45, 3.4, 0.8, "reporting.py\ntext tables + Gantt strips", ORANGE, fs=8.5)
    for cx in (1.85, 5.45, 9.1):
        arrow(ax, (cx, 2.65), (cx, 2.25))

    # outputs
    box(ax, 0.2, 0.2, 3.3, 0.75, "outputs/tables (CSV, MD)\noutputs/results.json", GREEN, fs=8.5)
    box(ax, 3.9, 0.2, 3.1, 0.75, "outputs/charts/*.png", GREEN, fs=8.5)
    box(ax, 7.4, 0.2, 3.4, 0.75, "terminal  ->  outputs/traces\n-> screenshots/", GREEN, fs=8.5)
    for cx in (1.85, 5.45, 9.1):
        arrow(ax, (cx, 1.45), (cx, 0.95))

    ax.set_title("System architecture and data flow", fontsize=12, fontweight="bold")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(OUT, dpi=150)


if __name__ == "__main__":
    main()
