"""Scheduler tests: textbook workloads, edge cases, invalid input."""
import pytest

from osim.common import InvalidInputError
from osim.scheduler import (IDLE, Process, fcfs, parse_processes, parse_workload, priority_np,
                            round_robin, run_all, sjf, srtf)

CLASSIC = [Process("P1", 0, 8), Process("P2", 1, 4), Process("P3", 2, 9), Process("P4", 3, 5)]


def waits(result):
    return {p: m["waiting"] for p, m in result.per_process.items()}


# ---- valid inputs, known answers ------------------------------------------
def test_fcfs_classic_average_waiting():
    r = fcfs(CLASSIC)
    assert waits(r) == {"P1": 0, "P2": 7, "P3": 10, "P4": 18}
    assert r.avg_waiting == pytest.approx(8.75)


def test_sjf_non_preemptive_classic():
    r = sjf(CLASSIC)
    assert [p for p, _, _ in r.gantt] == ["P1", "P2", "P4", "P3"]
    assert r.avg_waiting == pytest.approx(7.75)


def test_srtf_classic_average_waiting_is_6_5():
    assert srtf(CLASSIC).avg_waiting == pytest.approx(6.5)


def test_priority_non_preemptive_textbook():
    procs = [Process("P1", 0, 10, 3), Process("P2", 0, 1, 1), Process("P3", 0, 2, 4),
             Process("P4", 0, 1, 5), Process("P5", 0, 5, 2)]
    r = priority_np(procs)
    assert [p for p, _, _ in r.gantt] == ["P2", "P5", "P1", "P3", "P4"]
    assert r.avg_waiting == pytest.approx(8.2)


def test_round_robin_small_example():
    r = round_robin([Process("P1", 0, 5), Process("P2", 0, 3)], 2)
    assert r.per_process["P2"]["completion"] == 7
    assert r.per_process["P1"]["completion"] == 8
    assert waits(r) == {"P1": 3, "P2": 4}


def test_round_robin_new_arrival_queues_before_preempted_process():
    # P2 arrives during P1's first slice, so it must run before P1 gets the CPU again.
    r = round_robin([Process("P1", 0, 4), Process("P2", 1, 2)], 2)
    assert [p for p, _, _ in r.gantt][:2] == ["P1", "P2"]


# ---- invariants over every algorithm --------------------------------------
@pytest.mark.parametrize("quantum", [1, 2, 3, 7])
def test_invariants_for_all_algorithms(quantum):
    procs = [Process("A", 0, 5, 2), Process("B", 2, 3, 1), Process("C", 4, 6, 3), Process("D", 20, 2, 0)]
    for r in run_all(procs, quantum):
        for pid, m in r.per_process.items():
            assert m["turnaround"] == m["completion"] - m["arrival"]
            assert m["waiting"] == m["turnaround"] - m["burst"]
            assert m["waiting"] >= 0 and m["response"] >= 0
        run_time = {}
        for pid, s, e in r.gantt:
            if pid != IDLE:
                run_time[pid] = run_time.get(pid, 0) + e - s
        assert run_time == {p.pid: p.burst for p in procs}      # every burst fully served
        assert all(a[2] == b[1] for a, b in zip(r.gantt, r.gantt[1:]))  # no gaps/overlap


# ---- boundary cases --------------------------------------------------------
def test_single_process():
    r = fcfs([Process("P1", 0, 1)])
    assert r.avg_waiting == 0 and r.cpu_utilization == 100.0


def test_cpu_idle_gap_is_reported():
    r = fcfs([Process("P1", 0, 2), Process("P2", 10, 2)])
    assert (IDLE, 2, 10) in r.gantt
    assert r.cpu_utilization == pytest.approx(4 / 12 * 100)


def test_first_process_arrives_late_has_idle_prefix():
    r = srtf([Process("P1", 5, 3)])
    assert r.gantt[0] == (IDLE, 0, 5)


def test_quantum_larger_than_every_burst_behaves_like_fcfs():
    assert waits(round_robin(CLASSIC, 100)) == waits(fcfs(CLASSIC))


def test_workload_defaults_when_given_bare_list():
    procs, q = parse_workload([{"pid": "A", "arrival": 0, "burst": 1}])
    assert len(procs) == 1 and q == 3


# ---- invalid inputs --------------------------------------------------------
@pytest.mark.parametrize("rows, text", [
    ([], "non-empty"),
    ("abc", "non-empty"),
    ([{"pid": "P1", "arrival": 0}], "missing"),
    ([{"pid": "P1", "arrival": 0, "burst": 0}], "burst"),
    ([{"pid": "P1", "arrival": -1, "burst": 3}], "arrival"),
    ([{"pid": "P1", "arrival": 0, "burst": "x"}], "integer"),
    ([{"pid": "P1", "arrival": 0, "burst": 2.5}], "integer"),
    ([{"pid": "P1", "arrival": 0, "burst": True}], "integer"),
    ([{"pid": "", "arrival": 0, "burst": 2}], "empty"),
    ([{"pid": "P1", "arrival": 0, "burst": 1}, {"pid": "P1", "arrival": 1, "burst": 1}], "duplicate"),
    ([{"pid": "P1", "arrival": 0, "burst": 5000}], "burst"),
    (["not a dict"], "expected a JSON object"),
])
def test_invalid_process_rows_rejected(rows, text):
    with pytest.raises(InvalidInputError, match=text):
        parse_processes(rows)


@pytest.mark.parametrize("bad_q", [0, -2, "abc", 2.5])
def test_invalid_quantum(bad_q):
    with pytest.raises(InvalidInputError):
        round_robin(CLASSIC, bad_q)


def test_too_many_processes():
    rows = [{"pid": f"P{i}", "arrival": 0, "burst": 1} for i in range(201)]
    with pytest.raises(InvalidInputError, match="too many"):
        parse_processes(rows)
