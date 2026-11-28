"""Flask web API for the OS Resource-Management Simulator."""
from __future__ import annotations

import json
import traceback
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS

from osim import deadlock, disk, memory, scheduler
from osim.common import OSSimError, InvalidInputError, ROOT, require_int

app = Flask(__name__, static_folder="frontend", static_url_path="")
CORS(app)

DATA = ROOT / "data"


# ── Helpers ──────────────────────────────────────────────────────────────────
def _error(msg: str, code: int = 400):
    return jsonify({"error": str(msg)}), code


def _gantt_to_json(gantt):
    return [{"pid": pid, "start": s, "end": e} for pid, s, e in gantt]


# ── Serve frontend ──────────────────────────────────────────────────────────
@app.route("/")
def index():
    return send_from_directory("frontend", "index.html")


# ── CPU Scheduling ──────────────────────────────────────────────────────────
@app.route("/api/scheduling", methods=["POST"])
def api_scheduling():
    try:
        data = request.get_json(force=True)
        processes = data.get("processes", [])
        quantum = data.get("quantum", 3)

        procs = scheduler.parse_processes(processes)
        q = require_int(quantum, "quantum", 1, scheduler.MAX_BURST)
        results = scheduler.run_all(procs, q)

        out = []
        for r in results:
            out.append({
                "algorithm": r.algorithm,
                "gantt": _gantt_to_json(r.gantt),
                "per_process": r.per_process,
                "avg_waiting": round(r.avg_waiting, 2),
                "avg_turnaround": round(r.avg_turnaround, 2),
                "avg_response": round(r.avg_response, 2),
                "cpu_utilization": round(r.cpu_utilization, 2),
                "throughput": round(r.throughput, 4),
                "context_switches": r.context_switches,
                "makespan": r.makespan,
            })
        return jsonify({"results": out})
    except OSSimError as e:
        return _error(str(e))
    except Exception as e:
        traceback.print_exc()
        return _error(f"Unexpected error: {e}", 500)


# ── Page Replacement ────────────────────────────────────────────────────────
@app.route("/api/paging", methods=["POST"])
def api_paging():
    try:
        data = request.get_json(force=True)
        refs = memory.validate_references(data.get("references", []))
        frames = require_int(data.get("frames", 3), "frames", 1, memory.MAX_FRAMES)

        results = []
        for algo in memory.PAGE_ALGORITHMS:
            r = memory.simulate_pages(algo, refs, frames)
            steps = []
            for s in r.steps:
                steps.append({
                    "ref": s.ref,
                    "frames": [f if f is not None else None for f in s.frames],
                    "fault": s.fault,
                    "evicted": s.evicted,
                })
            results.append({
                "algorithm": r.algorithm,
                "frame_count": r.frame_count,
                "faults": r.faults,
                "hits": r.hits,
                "fault_rate": round(r.fault_rate, 4),
                "hit_ratio": round(r.hit_ratio, 4),
                "steps": steps,
            })

        # Fault curves
        lo = data.get("frame_range_lo", 1)
        hi = data.get("frame_range_hi", min(len(set(refs)), 10))
        curves = {}
        for algo in memory.PAGE_ALGORITHMS:
            curves[algo] = {str(f): memory.simulate_pages(algo, refs, f).faults
                            for f in range(lo, hi + 1)}

        # Belady's anomaly detection
        fifo_curve = {int(k): v for k, v in curves.get("FIFO", {}).items()}
        anomalies = memory.detect_belady(fifo_curve) if fifo_curve else []

        return jsonify({
            "results": results,
            "curves": curves,
            "belady_anomalies": anomalies,
        })
    except OSSimError as e:
        return _error(str(e))
    except Exception as e:
        traceback.print_exc()
        return _error(f"Unexpected error: {e}", 500)


# ── Memory Allocation ───────────────────────────────────────────────────────
@app.route("/api/allocation", methods=["POST"])
def api_allocation():
    try:
        data = request.get_json(force=True)
        parts = data.get("partitions", [])
        reqs = data.get("requests", [])

        results = []
        for strat in memory.ALLOC_STRATEGIES:
            r = memory.allocate(strat, list(parts), list(reqs))
            placements = []
            for p in r.placements:
                placements.append({
                    "request_size": p.request,
                    "placed": p.placed,
                    "hole_base": p.hole_base,
                    "hole_size_before": p.hole_size_before,
                })
            results.append({
                "strategy": r.strategy,
                "placements": placements,
                "holes": [{"base": b, "size": s} for b, s in r.holes],
                "allocated": r.allocated,
                "failed": r.failed,
                "free_total": r.free_total,
                "largest_hole": r.largest_hole,
                "ext_frag_failures": r.external_fragmentation_failures,
            })
        return jsonify({"results": results, "partitions": parts, "requests": reqs})
    except OSSimError as e:
        return _error(str(e))
    except Exception as e:
        traceback.print_exc()
        return _error(f"Unexpected error: {e}", 500)


# ── Banker's Algorithm ──────────────────────────────────────────────────────
@app.route("/api/banker", methods=["POST"])
def api_banker():
    try:
        data = request.get_json(force=True)
        state = deadlock.BankerState.from_dict(data)
        safety = deadlock.safety_check(state)

        safety_steps = []
        for s in safety.steps:
            safety_steps.append({
                "pid": s.pid,
                "need": s.need,
                "work_before": s.work_before,
                "work_after": s.work_after,
            })

        # Process requests
        req_results = []
        live = state
        for item in data.get("requests", []):
            rr = deadlock.request_resources(live, item["pid"], item["request"])
            req_results.append({
                "pid": item["pid"],
                "request": item["request"],
                "status": rr.status,
                "message": rr.message,
                "sequence": rr.sequence,
            })
            if rr.granted and rr.new_state is not None:
                live = rr.new_state

        return jsonify({
            "state": {
                "processes": state.processes,
                "resources": state.resources,
                "available": state.available,
                "maximum": state.maximum,
                "allocation": state.allocation,
                "need": state.need,
                "total": state.total,
            },
            "safety": {
                "safe": safety.safe,
                "sequence": safety.sequence,
                "steps": safety_steps,
                "stuck": safety.stuck,
            },
            "requests": req_results,
        })
    except OSSimError as e:
        return _error(str(e))
    except Exception as e:
        traceback.print_exc()
        return _error(f"Unexpected error: {e}", 500)


# ── Deadlock Detection ──────────────────────────────────────────────────────
@app.route("/api/detection", methods=["POST"])
def api_detection():
    try:
        data = request.get_json(force=True)
        available = data["available"]
        allocation = data["allocation"]
        request_matrix = data["request"]
        processes = data.get("processes")

        result = deadlock.detect_deadlock(available, allocation, request_matrix, processes)
        return jsonify({
            "deadlocked": result.deadlocked,
            "sequence": result.sequence,
            "has_deadlock": result.has_deadlock,
        })
    except OSSimError as e:
        return _error(str(e))
    except Exception as e:
        traceback.print_exc()
        return _error(f"Unexpected error: {e}", 500)


# ── Disk Scheduling ─────────────────────────────────────────────────────────
@app.route("/api/disk", methods=["POST"])
def api_disk():
    try:
        data = request.get_json(force=True)
        requests_list = data.get("requests", [])
        head = require_int(data.get("head", 53), "head", 0)
        disk_size = require_int(data.get("disk_size", 200), "disk_size", 2, disk.MAX_CYLINDERS)
        direction = data.get("direction", "up")

        results = disk.run_all(requests_list, head, disk_size, direction)
        out = []
        for r in results:
            out.append({
                "algorithm": r.algorithm,
                "head": r.head,
                "path": r.path,
                "service_order": r.service_order,
                "total_movement": r.total_movement,
                "avg_seek": round(r.avg_seek, 2),
            })
        return jsonify({"results": out, "disk_size": disk_size})
    except OSSimError as e:
        return _error(str(e))
    except Exception as e:
        traceback.print_exc()
        return _error(f"Unexpected error: {e}", 500)


# ── Default data endpoints ──────────────────────────────────────────────────
@app.route("/api/defaults/<module>")
def api_defaults(module):
    files = {
        "scheduling": "processes.json",
        "paging": "page_refs.json",
        "allocation": "alloc.json",
        "banker": "banker.json",
        "detection": "detection.json",
        "disk": "disk.json",
    }
    if module not in files:
        return _error(f"Unknown module: {module}", 404)
    path = DATA / files[module]
    if not path.is_file():
        return _error(f"Default data file not found: {path}", 404)
    return jsonify(json.loads(path.read_text(encoding="utf-8")))


if __name__ == "__main__":
    print("Starting OS Resource Simulator Web UI on http://localhost:5000")
    app.run(debug=True, port=5000)

