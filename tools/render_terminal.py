#!/usr/bin/env python3
"""Render a captured text file as a terminal-style PNG.

    render_terminal.py INPUT.txt OUTPUT.png --title "$ python3 main.py sched" [--head N | --tail N]

The image is drawn from the REAL captured program output (nothing is retyped);
it only adds a dark terminal-window frame. Replace with genuine screenshots from your own
terminal if your course insists on them.
"""
import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

MAX_COLS = 118
FONT = 9


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("input")
    ap.add_argument("output")
    ap.add_argument("--title", default="terminal")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--head", type=int)
    g.add_argument("--tail", type=int)
    args = ap.parse_args()

    lines = Path(args.input).read_text(encoding="utf-8", errors="replace").rstrip("\n").splitlines()
    if args.head:
        lines = lines[: args.head]
    elif args.tail:
        lines = lines[-args.tail:]
    lines = [ln.expandtabs(4)[:MAX_COLS] for ln in lines] or ["(no output)"]

    cols = max(len(ln) for ln in lines)
    width = max(6.5, cols * FONT * 0.602 / 72 + 0.6)
    height = len(lines) * FONT * 1.25 / 72 + 0.95
    fig = plt.figure(figsize=(width, height), facecolor="#1e1e1e")
    # title bar
    fig.patches.append(plt.Rectangle((0, 1 - 0.42 / height), 1, 0.42 / height, transform=fig.transFigure,
                                     facecolor="#323233", edgecolor="none"))
    for i, colour in enumerate(("#ff5f56", "#ffbd2e", "#27c93f")):
        fig.patches.append(plt.Circle((0.22 / width * (i + 1) + 0.02, 1 - 0.21 / height), 0.06 / width * 1.0,
                                      transform=fig.transFigure, facecolor=colour, edgecolor="none"))
    fig.text(0.5, 1 - 0.21 / height, args.title, color="#cccccc", ha="center", va="center",
             fontsize=8, family="DejaVu Sans")
    fig.text(0.3 / width, 1 - 0.55 / height, "\n".join(lines), color="#d4d4d4", ha="left", va="top",
             fontsize=FONT, family="DejaVu Sans Mono", linespacing=1.25)
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.output, dpi=130, facecolor=fig.get_facecolor())


if __name__ == "__main__":
    main()
