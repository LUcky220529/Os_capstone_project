#!/usr/bin/env python3
"""Build report/Capstone_Report.pdf from outputs/ (numbers are read, not typed)."""
import csv
import json
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (Image, KeepTogether, PageBreak, Paragraph,
                                SimpleDocTemplate, Spacer, Table, TableStyle)
from PIL import Image as PILImage

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "report" / "Capstone_Report.pdf"
W = A4[0] - 4 * cm

ss = getSampleStyleSheet()
H1 = ParagraphStyle("H1", parent=ss["Heading1"], fontSize=15, spaceBefore=10, spaceAfter=6)
H2 = ParagraphStyle("H2", parent=ss["Heading2"], fontSize=11.5, spaceBefore=8, spaceAfter=4)
B = ParagraphStyle("B", parent=ss["BodyText"], fontSize=9.5, leading=13)
CAP = ParagraphStyle("CAP", parent=B, fontSize=8.5, textColor=colors.HexColor("#555555"),
                     alignment=TA_CENTER, spaceAfter=8)
TITLE = ParagraphStyle("T", parent=ss["Title"], fontSize=22, spaceAfter=6)
SUB = ParagraphStyle("S", parent=B, fontSize=11, alignment=TA_CENTER)
CELL = ParagraphStyle("C", parent=B, fontSize=8, leading=10)


def rows(name):
    with open(ROOT / "outputs" / "tables" / name, newline="") as f:
        return list(csv.reader(f))


def table(data, widths=None, fs=8):
    data = [[Paragraph(str(c), CELL) for c in r] for r in data]
    t = Table(data, colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#DDE6F0")),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#999999")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
    ]))
    return t


def img(path, caption, width=W):
    p = ROOT / path
    w, h = PILImage.open(p).size
    return KeepTogether([Image(str(p), width=width, height=width * h / w),
                         Paragraph(caption, CAP)])


def bullets(items):
    return [Paragraph("&bull; " + i, B) for i in items]


def footer(c, d):
    c.saveState()
    c.setFont("Helvetica", 8)
    c.drawCentredString(A4[0] / 2, 1.2 * cm, f"OS Resource-Management Simulator - page {d.page}")
    c.restoreState()


def main():
    res = json.load(open(ROOT / "outputs" / "results.json"))
    obs = res["observations"]
    s = []

    # ---- Title -----------------------------------------------------------
    s += [Spacer(1, 3 * cm), Paragraph("OS Resource-Management Simulator", TITLE),
          Paragraph("Integrated Python + Bash Capstone Project", SUB), Spacer(1, 1 * cm),
          Paragraph("Name: ______________________ &nbsp;&nbsp; Roll No.: ______________", SUB),
          Spacer(1, 1.2 * cm),
          Paragraph("Process scheduling &middot; Page replacement &middot; Memory allocation "
                    "&middot; Banker's algorithm &middot; Deadlock detection &middot; Disk scheduling", SUB),
          Spacer(1, 1 * cm), img("docs/architecture.png", "Figure 1 - Architecture and data flow", W),
          PageBreak()]

    # ---- Phase 1 ---------------------------------------------------------
    s += [Paragraph("1. System design and planning", H1),
          Paragraph("<b>Problem.</b> Operating systems must share CPU, memory and storage among "
                    "competing processes. Choosing the algorithm that does this well needs "
                    "measurement, so this project implements the classic algorithms, runs them on "
                    "identical datasets and compares the results.", B),
          Paragraph("<b>Modules.</b>", B)]
    s.append(table([
        ["Module", "File", "Algorithms", "Main data structures"],
        ["CPU scheduling", "osim/scheduler.py", "FCFS, SJF, SRTF, Priority (NP/P), Round Robin",
         "process records, ready queue / heap, Gantt segment list"],
        ["Memory", "osim/memory.py", "FIFO, LRU, OPT paging; first/best/worst-fit allocation",
         "frame list, deque, hole list"],
        ["Deadlock", "osim/deadlock.py", "Banker's safety + request, deadlock detection",
         "Available vector, Max/Allocation/Need matrices"],
        ["Storage", "osim/disk.py", "FCFS, SSTF, SCAN, C-SCAN, LOOK, C-LOOK", "sorted request list"],
        ["Support", "common, reporting, charts, analysis, bashbridge", "validation, tables, charts, "
         "logging, Bash calls", "-"],
    ], [2.4 * cm, 3.6 * cm, 6 * cm, 5 * cm]))
    s += [Spacer(1, 6), Paragraph("<b>Workflow.</b> JSON input (<i>data/</i>) &rarr; validation "
          "(<i>common.py</i>) &rarr; algorithm &rarr; result objects &rarr; tables/charts "
          "(<i>outputs/</i>) and activity log (<i>logs/</i>). A menu (<i>main.py</i>) and a Bash "
          "driver (<i>run.sh</i>) sit on top; Bash helpers feed live host data into the modules.", B),
          Paragraph("<b>Implementation plan.</b> (1) validated common layer; (2) each module with "
                    "unit tests written against textbook answers; (3) analysis layer that runs all "
                    "algorithms on shared datasets; (4) Bash integration; (5) evidence capture "
                    "and documentation.", B)]

    # ---- Phase 2 ---------------------------------------------------------
    s += [Paragraph("2. Core resource-management modules", H1),
          Paragraph("Four major OS modules are implemented (the brief asks for three). Algorithms "
                    "are reusable functions that return result objects, so the menu, the analysis "
                    "layer and the tests all share one implementation. Bash is integrated where it "
                    "adds real value:", B)]
    s.append(table([
        ["Bash script", "Python caller", "Integration"],
        ["scripts/proc_snapshot.sh", "bashbridge.live_processes()",
         "real <i>ps</i> output becomes scheduler input (menu 7)"],
        ["scripts/gen_refs.sh", "bashbridge.generate_reference_string()",
         "seeded page-reference string from <i>$RANDOM</i> feeds paging (menu 8)"],
        ["scripts/sysinfo.sh", "bashbridge.system_summary()", "kernel, CPUs, memory, disk"],
        ["scripts/log_summary.sh", "bashbridge.log_summary()", "awk/grep summary of the activity log"],
        ["run.sh", "-", "driver: check, test, demo, menu, all"],
    ], [4.2 * cm, 5.4 * cm, 7.4 * cm]))
    s += [Spacer(1, 4),
          Paragraph("Python calls Bash through <i>subprocess</i> with an argument list (no "
                    "<i>shell=True</i>), validates integers first, and the scripts re-validate. "
                    "The menu offers 11 options and never crashes on bad input.", B)]
    s.append(img("screenshots/01_menu.png", "Figure 2 - Interactive menu", W * 0.6))

    # ---- Phase 3 ---------------------------------------------------------
    s += [PageBreak(), Paragraph("3. Analysis and comparison", H1),
          Paragraph("All algorithms run on the same datasets in <i>data/</i> (textbook examples, so "
                    "results can be verified by hand).", B),
          Paragraph("3.1 CPU scheduling (8 processes, RR quantum 3)", H2)]
    sc = rows("scheduling_comparison.csv")
    s.append(table(sc, [2.4 * cm, 2.1 * cm, 2.3 * cm, 2.2 * cm, 2.3 * cm, 2.6 * cm, 2.4 * cm]))
    s += [Spacer(1, 6), img("outputs/charts/scheduling_metrics.png", "Figure 3 - Scheduling metrics", W * 0.85),
          img("outputs/charts/scheduling_gantt.png", "Figure 4 - Gantt charts", W * 0.8),
          Paragraph(f"<b>Observation.</b> {obs[0]} {obs[1]}", B),
          Paragraph("3.2 Page replacement", H2)]
    pf = rows("page_faults_by_frames.csv")
    s.append(table(pf, [3 * cm, 3 * cm, 3 * cm, 3 * cm]))
    s += [Spacer(1, 6), img("outputs/charts/page_faults.png", "Figure 5 - Page faults vs frames", W * 0.7),
          img("outputs/charts/belady.png", "Figure 6 - Belady's anomaly under FIFO", W * 0.7),
          Paragraph(f"<b>Observation.</b> {obs[2]} {obs[3]}", B),
          Paragraph("3.3 Contiguous memory allocation", H2),
          table(rows("allocation_comparison.csv"), [2.5 * cm, 2.2 * cm, 2 * cm, 3 * cm, 2.6 * cm, 4 * cm]),
          Spacer(1, 4), Paragraph(f"<b>Observation.</b> {obs[4]}", B),
          Paragraph("3.4 Deadlock avoidance and detection", H2),
          img("outputs/charts/banker_safety.png", "Figure 7 - Banker's safety sequence", W * 0.7),
          table(rows("deadlock_requests.csv"), [2 * cm, 4 * cm, 5 * cm]), Spacer(1, 4),
          Paragraph(f"<b>Observation.</b> {obs[5]} {obs[6]}", B),
          Paragraph("3.5 Disk scheduling (head 53, 8 requests)", H2),
          table(rows("disk_comparison.csv"), [2.2 * cm, 3 * cm, 2.6 * cm, 8.2 * cm]), Spacer(1, 6),
          img("outputs/charts/disk.png", "Figure 8 - Total head movement", W * 0.7),
          img("outputs/charts/disk_paths.png", "Figure 9 - Head paths", W * 0.8),
          Paragraph(f"<b>Observation.</b> {obs[7]}", B)]

    # ---- Phase 4 ---------------------------------------------------------
    s += [PageBreak(), Paragraph("4. Testing and reliability", H1),
          Paragraph("176 automated pytest cases cover valid, invalid and boundary inputs for every "
                    "module, file loading, logging, the Bash bridge and end-to-end CLI/menu runs. "
                    "Expected values are textbook results (e.g. FCFS average wait 8.75; FIFO/LRU/OPT "
                    "= 15/12/9 faults). The catalogue is in <i>docs/TEST_CASES.md</i>.", B)]
    s += bullets([
        "<b>Valid:</b> hand-checked textbook answers; invariants (turnaround = completion - arrival, "
        "every burst fully served) for all algorithms.",
        "<b>Invalid:</b> wrong types (incl. bool/float), negative or zero values, empty lists, duplicate "
        "pids, mismatched matrix shapes, head outside disk, request above need, malformed/missing JSON.",
        "<b>Boundary:</b> one frame, more frames than pages, single reference, CPU idle gaps, "
        "quantum larger than all bursts, size limits.",
        "<b>Exception handling:</b> all expected failures derive from <i>OSSimError</i>; exit code 2 for "
        "bad input, 1 for unexpected errors (logged with traceback, never printed raw); shell "
        "injection attempts are rejected.",
        "<b>Logging:</b> <i>logs/activity.log</i> records timestamp | level | module | message for "
        "every action, warning and error; summarised by a Bash script."])
    s += [Spacer(1, 6), img("screenshots/07_tests.png", "Figure 10 - Test run", W * 0.75),
          img("screenshots/06_error_handling.png", "Figure 11 - Error handling on invalid input", W * 0.8)]

    # ---- Phase 5 ---------------------------------------------------------
    s += [PageBreak(), Paragraph("5. Documentation and demonstration", H1),
          Paragraph("<b>How to run</b> (details in README.md):", B),
          Paragraph("<font face='Courier' size=8.5>chmod +x run.sh scripts/*.sh<br/>"
                    "./run.sh check &nbsp;# environment<br/>./run.sh menu &nbsp;# interactive<br/>"
                    "./run.sh demo &nbsp;# full analysis to outputs/<br/>./run.sh test &nbsp;# 176 tests<br/>"
                    "./run.sh all &nbsp;&nbsp;# everything + evidence</font>", B),
          Spacer(1, 4),
          Paragraph("<b>Evidence delivered:</b> source code (osim/), README, sample inputs (data/, "
                    "samples/), output traces (outputs/traces/), screenshots (screenshots/), tables "
                    "and charts (outputs/), test cases (tests/, docs/TEST_CASES.md) and this report.", B),
          Spacer(1, 4),
          img("screenshots/02_scheduling_comparison.png", "Figure 12 - Scheduling comparison output", W * 0.8),
          img("screenshots/08_bash_integration.png", "Figure 13 - Bash integration output", W * 0.5),
          Paragraph("Originality and design decisions", H2)]
    s += bullets([
        "Algorithms are written from the textbook descriptions; only the datasets are classic examples.",
        "The comparison text is computed from the results rather than typed in.",
        "Bash is used for live process data, reproducible reference strings, host facts and log "
        "analysis, not as a decorative wrapper.",
        "Priority: lower number = higher priority. SCAN/C-SCAN go to the disk edge, LOOK/C-LOOK stop "
        "at the last request; the C-SCAN return jump is counted."])
    s += [Paragraph("Limitations", H2),
          Paragraph("Simulation only: no real paging, single CPU, no I/O-bound burst model, disk model "
                    "ignores rotational delay, and the random reference generator has no locality.", B),
          Paragraph("Conclusion", H2),
          Paragraph("No algorithm wins on every metric: SRTF minimises waiting but needs burst "
                    "knowledge, RR gives the best response at the cost of context switches, OPT bounds "
                    "paging performance but is unrealisable, FIFO suffers Belady's anomaly, best-fit "
                    "avoided the fragmentation failures, Banker's avoidance keeps the system safe at the "
                    "cost of delaying some requests, and SSTF/LOOK minimise seek distance while sweeps "
                    "bound waiting. The right choice depends on the workload and the metric that matters.", B)]

    SimpleDocTemplate(str(OUT), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm,
                      topMargin=1.8 * cm, bottomMargin=2 * cm,
                      title="OS Resource-Management Simulator - Capstone Report").build(
        s, onFirstPage=footer, onLaterPages=footer)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
