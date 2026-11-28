"""Phase 3: run every module on the common datasets, compare, and write evidence
(CSV + Markdown tables, PNG charts, results.json, computed observations)."""
from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from . import charts, deadlock, disk, memory, reporting, scheduler
from .common import ROOT, get_logger, load_json, require_keys

DATA = ROOT / "data"


def _write_csv(path: Path, headers: list[str], rows: list[list[Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(headers)
        for row in rows:
            writer.writerow([f"{c:.2f}" if isinstance(c, float) else c for c in row])


def _md_table(headers: list[str], rows: list[list[Any]]) -> str:
    def f(c: Any) -> str:
        return f"{c:.2f}" if isinstance(c, float) else str(c)
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    lines += ["| " + " | ".join(f(c) for c in r) + " |" for r in rows]
    return "\n".join(lines)


def run_full_analysis(out_dir: Path | str = ROOT / "outputs", data_dir: Path | str = DATA) -> dict[str, Any]:
    out = Path(out_dir)
    data_dir = Path(data_dir)
    tables, chart_dir = out / "tables", out / "charts"
    log = get_logger()
    log.info("Full analysis started (data=%s, out=%s)", data_dir, out)
    results: dict[str, Any] = {}
    text: list[str] = []
    obs: list[str] = []

    # ------------------------------------------------------------ scheduling
    procs, quantum = scheduler.parse_workload(load_json(data_dir / "processes.json"))
    sched = scheduler.run_all(procs, quantum)
    rows = [[r.algorithm, r.avg_waiting, r.avg_turnaround, r.avg_response,
             r.cpu_utilization, r.throughput, r.context_switches] for r in sched]
    heads = ["Algorithm", "Avg waiting", "Avg turnaround", "Avg response",
             "CPU utilisation %", "Throughput (proc/unit)", "Context switches"]
    _write_csv(tables / "scheduling_comparison.csv", heads, rows)
    (tables / "scheduling_comparison.md").write_text(_md_table(heads, rows) + "\n", encoding="utf-8")
    pp_rows = [[r.algorithm, pid, m["arrival"], m["burst"], m["completion"], m["turnaround"],
                m["waiting"], m["response"]] for r in sched for pid, m in r.per_process.items()]
    _write_csv(tables / "scheduling_per_process.csv",
               ["Algorithm", "PID", "Arrival", "Burst", "Completion", "Turnaround", "Waiting", "Response"], pp_rows)
    charts.gantt_chart(sched, chart_dir / "scheduling_gantt.png")
    charts.scheduling_metrics_chart(sched, chart_dir / "scheduling_metrics.png")
    text.append(reporting.schedule_comparison(sched))
    best_w = min(sched, key=lambda r: r.avg_waiting)
    worst_w = max(sched, key=lambda r: r.avg_waiting)
    best_r = min(sched, key=lambda r: r.avg_response)
    most_cs = max(sched, key=lambda r: r.context_switches)
    fcfs = next(r for r in sched if r.algorithm == "FCFS")
    obs.append(
        f"Scheduling: {best_w.algorithm} gave the lowest average waiting time ({best_w.avg_waiting:.2f}) and "
        f"{worst_w.algorithm} the highest ({worst_w.avg_waiting:.2f}); FCFS sat at {fcfs.avg_waiting:.2f}."
    )
    obs.append(
        f"Scheduling: {best_r.algorithm} achieved the best average response time ({best_r.avg_response:.2f}); "
        f"{most_cs.algorithm} paid for its responsiveness with the most context switches ({most_cs.context_switches})."
    )
    results["scheduling"] = {
        "quantum": quantum,
        "rows": {r.algorithm: {"avg_waiting": r.avg_waiting, "avg_turnaround": r.avg_turnaround,
                               "avg_response": r.avg_response, "cpu_util": r.cpu_utilization,
                               "throughput": r.throughput, "context_switches": r.context_switches}
                 for r in sched},
        "best_waiting": best_w.algorithm, "worst_waiting": worst_w.algorithm,
    }

    # ------------------------------------------------------ page replacement
    pdata = load_json(data_dir / "page_refs.json")
    refs, frames, raw = memory.parse_page_input(pdata)
    lo, hi = raw.get("frame_range", [1, 7])
    page_results = [memory.simulate_pages(a, refs, frames) for a in memory.PAGE_ALGORITHMS]
    text.append(reporting.page_comparison(page_results))
    curves = {a: memory.fault_curve(refs, a, range(lo, hi + 1)) for a in memory.PAGE_ALGORITHMS}
    _write_csv(tables / "page_faults_by_frames.csv", ["Frames"] + list(curves),
               [[f] + [curves[a][f] for a in curves] for f in range(lo, hi + 1)])
    charts.page_fault_chart(curves, chart_dir / "page_faults.png",
                            "Page faults vs number of frames (20-reference string)")
    brefs = memory.validate_references(raw.get("belady_references", [1, 2, 3, 4, 1, 2, 5, 1, 2, 3, 4, 5]))
    bcurves = {a: memory.fault_curve(brefs, a, range(1, 7)) for a in memory.PAGE_ALGORITHMS}
    charts.page_fault_chart(bcurves, chart_dir / "belady.png",
                            "Belady's anomaly string: FIFO faults rise with more frames")
    anomalies = memory.detect_belady(bcurves["FIFO"])
    opt_same = {r.algorithm: r.faults for r in page_results}
    obs.append(
        f"Paging: with {frames} frames OPT incurred {opt_same['OPT']} faults, LRU {opt_same['LRU']} and "
        f"FIFO {opt_same['FIFO']} on {len(refs)} references; OPT is the lower bound no real policy can beat."
    )
    if anomalies:
        a = anomalies[0]
        stack = [n for n in ("LRU", "OPT") if not memory.detect_belady(bcurves[n])]
        obs.append(
            f"Paging: Belady's anomaly reproduced - FIFO went from {a[1]} faults at {a[0]} frames to "
            f"{a[3]} faults at {a[2]} frames"
            + (f", while {' and '.join(stack)} never got worse as frames were added." if stack else ".")
        )
    results["paging"] = {"frames": frames, "faults": opt_same,
                         "curves": {a: {str(k): v for k, v in c.items()} for a, c in curves.items()},
                         "belady_fifo": {str(k): v for k, v in bcurves["FIFO"].items()},
                         "belady_anomalies": anomalies}

    # ------------------------------------------------- contiguous allocation
    parts, reqs = memory.parse_allocation_input(load_json(data_dir / "alloc.json"))
    alloc = [memory.allocate(s, parts, reqs) for s in memory.ALLOC_STRATEGIES]
    arows = [[f"{r.strategy}-fit", r.allocated, r.failed, r.free_total, r.largest_hole,
              r.external_fragmentation_failures] for r in alloc]
    aheads = ["Strategy", "Allocated", "Failed", "Free memory left", "Largest hole",
              "Failures due to fragmentation"]
    _write_csv(tables / "allocation_comparison.csv", aheads, arows)
    charts.allocation_chart(alloc, chart_dir / "allocation.png")
    text.append(reporting.format_table(aheads, arows, title="Contiguous allocation comparison"))
    full = [r.strategy for r in alloc if r.failed == 0]
    failed = [f"{r.strategy}-fit ({r.failed} failed)" for r in alloc if r.failed]
    frag = [r.strategy + "-fit" for r in alloc if r.external_fragmentation_failures]
    obs.append(
        "Allocation: "
        + (f"{', '.join(full)}-fit placed every request" if full else "no strategy placed every request")
        + (f"; {', '.join(failed)} could not place all requests" if failed else "")
        + (f", and for {', '.join(frag)} the failure was external fragmentation "
           "(enough total free memory, but no single hole big enough)." if frag else ".")
    )
    results["allocation"] = {r.strategy: {"allocated": r.allocated, "failed": r.failed,
                                         "free": r.free_total, "largest_hole": r.largest_hole}
                             for r in alloc}

    # -------------------------------------------------------------- deadlock
    state = deadlock.BankerState.from_dict(load_json(data_dir / "banker.json"))
    bdata = load_json(data_dir / "banker.json")
    safety = deadlock.safety_check(state)
    charts.banker_chart(safety, state.resources, state.available, chart_dir / "banker_safety.png")
    text.append("Banker's algorithm - initial state\n" + reporting.banker_state_text(state))
    text.append(reporting.safety_text(safety))
    req_out = []
    live = state  # requests are applied in order; a granted one changes the state
    for item in bdata.get("requests", []):
        rr = deadlock.request_resources(live, item["pid"], item["request"])
        text.append(reporting.request_text(item["pid"], item["request"], rr))
        req_out.append({"pid": item["pid"], "request": item["request"], "status": rr.status})
        if rr.granted and rr.new_state is not None:
            live = rr.new_state
    ddata = load_json(data_dir / "detection.json")
    require_keys(ddata, ["available", "allocation", "scenarios"], "detection data")
    det_out = []
    for sc in ddata["scenarios"]:
        dr = deadlock.detect_deadlock(ddata["available"], ddata["allocation"], sc["request"],
                                      ddata.get("processes"))
        text.append(reporting.detection_text(sc["name"], dr))
        det_out.append({"scenario": sc["name"], "deadlocked": dr.deadlocked})
    _write_csv(tables / "deadlock_requests.csv", ["Process", "Request", "Outcome"],
               [[r["pid"], " ".join(map(str, r["request"])), r["status"]] for r in req_out])
    granted = [r for r in req_out if r["status"] == "GRANTED"]
    denied = [r for r in req_out if r["status"] != "GRANTED"]
    reasons = []
    if any(r["status"] == "WAIT_RESOURCES" for r in denied):
        reasons.append("one made to wait for lack of available resources")
    if any(r["status"] == "DENIED_UNSAFE" for r in denied):
        reasons.append("one refused because it would leave the system unsafe")
    obs.append(
        f"Deadlock: the initial state is {'safe' if safety.safe else 'unsafe'}"
        + (f" (sequence {' -> '.join(safety.sequence)})" if safety.safe else "")
        + f"; {len(granted)} of {len(req_out)} test requests {'was' if len(granted) == 1 else 'were'} granted"
        + (f" and {len(denied)} not ({'; '.join(reasons)})." if denied else ".")
    )
    dl = [d for d in det_out if d["deadlocked"]]
    if dl:
        obs.append(f"Deadlock: detection found a deadlock only in scenario '{dl[0]['scenario']}' "
                   f"(processes {', '.join(dl[0]['deadlocked'])}).")
    results["deadlock"] = {"safe": safety.safe, "sequence": safety.sequence,
                           "requests": req_out, "detection": det_out}

    # ------------------------------------------------------------------ disk
    dinfo = disk.parse_disk_input(load_json(data_dir / "disk.json"))
    dres = disk.run_all(dinfo["requests"], dinfo["head"], dinfo["disk_size"], dinfo["direction"])
    drows = [[r.algorithm, r.total_movement, r.avg_seek, " ".join(map(str, r.service_order))] for r in dres]
    dheads = ["Algorithm", "Total head movement", "Avg per request", "Service order"]
    _write_csv(tables / "disk_comparison.csv", dheads, drows)
    charts.disk_chart(dres, chart_dir / "disk.png")
    charts.disk_paths_chart(dres, chart_dir / "disk_paths.png")
    text.append(reporting.disk_comparison(dres))
    best_d = min(dres, key=lambda r: r.total_movement)
    worst_d = max(dres, key=lambda r: r.total_movement)
    fcfs_d = next(r for r in dres if r.algorithm == "FCFS")
    sweep = min((r for r in dres if r.algorithm not in ("FCFS", "SSTF")), key=lambda r: r.total_movement)
    obs.append(
        f"Disk: {best_d.algorithm} moved the head least ({best_d.total_movement} cylinders) and "
        f"{worst_d.algorithm} most ({worst_d.total_movement})"
        + (f"; FCFS needed {fcfs_d.total_movement}" if worst_d is not fcfs_d else "")
        + f". Among the sweep-based policies {sweep.algorithm} was best ({sweep.total_movement}); unlike "
        "greedy SSTF, sweeps bound how long any request can wait."
    )
    results["disk"] = {r.algorithm: r.total_movement for r in dres}

    results["observations"] = obs
    (out / "results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    log.info("Full analysis finished; %d observations", len(obs))
    text.append("Technical observations:\n" + "\n".join(f"  - {o}" for o in obs))
    results["_text"] = "\n\n".join(text)
    return results
