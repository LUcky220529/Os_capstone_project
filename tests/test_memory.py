"""Paging and contiguous-allocation tests."""
import pytest

from osim.common import InvalidInputError
from osim.memory import (allocate, detect_belady, fault_curve, parse_allocation_input,
                         simulate_pages)

TEXTBOOK = [7, 0, 1, 2, 0, 3, 0, 4, 2, 3, 0, 3, 2, 1, 2, 0, 1, 7, 0, 1]
BELADY = [1, 2, 3, 4, 1, 2, 5, 1, 2, 3, 4, 5]


# ---- page replacement ------------------------------------------------------
@pytest.mark.parametrize("algo, faults", [("FIFO", 15), ("LRU", 12), ("OPT", 9)])
def test_textbook_fault_counts(algo, faults):
    assert simulate_pages(algo, TEXTBOOK, 3).faults == faults


def test_belady_anomaly_for_fifo():
    assert simulate_pages("FIFO", BELADY, 3).faults == 9
    assert simulate_pages("FIFO", BELADY, 4).faults == 10
    assert detect_belady(fault_curve(BELADY, "FIFO", range(1, 6))) != []


def test_lru_and_opt_have_no_belady_anomaly():
    for algo in ("LRU", "OPT"):
        assert detect_belady(fault_curve(BELADY, algo, range(1, 8))) == []


def test_opt_is_never_worse_than_fifo_or_lru():
    for frames in range(1, 8):
        opt = simulate_pages("OPT", TEXTBOOK, frames).faults
        assert opt <= simulate_pages("FIFO", TEXTBOOK, frames).faults
        assert opt <= simulate_pages("LRU", TEXTBOOK, frames).faults


def test_algorithm_name_is_case_insensitive():
    assert simulate_pages("lru", TEXTBOOK, 3).faults == 12


def test_trace_records_eviction():
    res = simulate_pages("FIFO", [1, 2, 3, 4], 3)
    assert res.steps[-1].evicted == 1 and res.steps[-1].frames == (4, 2, 3)


# ---- boundary --------------------------------------------------------------
def test_single_frame_every_change_faults():
    assert simulate_pages("LRU", [1, 2, 1, 2], 1).faults == 4


def test_more_frames_than_pages_only_cold_misses():
    assert simulate_pages("FIFO", [1, 2, 3, 1, 2, 3], 10).faults == 3


def test_repeated_reference_hits():
    res = simulate_pages("LRU", [5, 5, 5, 5], 2)
    assert res.faults == 1 and res.hit_ratio == 0.75


def test_single_reference():
    assert simulate_pages("OPT", [0], 1).faults == 1


# ---- invalid input ---------------------------------------------------------
@pytest.mark.parametrize("refs, frames, text", [
    ([], 3, "at least 1"),
    ([1, -2], 3, ">= 0"),
    ([1, "a"], 3, "integer"),
    ("123", 3, "list"),
    ([1, 2], 0, "frames"),
    ([1, 2], 65, "frames"),
    ([1, 2], "x", "integer"),
    ([10000], 2, "<="),
])
def test_invalid_page_input(refs, frames, text):
    with pytest.raises(InvalidInputError, match=text):
        simulate_pages("FIFO", refs, frames)


def test_unknown_page_algorithm():
    with pytest.raises(InvalidInputError, match="unknown page algorithm"):
        simulate_pages("CLOCKWORK", [1], 1)


# ---- contiguous allocation -------------------------------------------------
PARTS, REQS = [100, 500, 200, 300, 600], [212, 417, 112, 426]


def test_first_fit_fails_last_request():
    r = allocate("first", PARTS, REQS)
    assert [p.placed for p in r.placements] == [True, True, True, False]
    assert r.external_fragmentation_failures == 1


def test_best_fit_places_everything():
    r = allocate("best", PARTS, REQS)
    assert r.failed == 0
    assert [p.hole_size_before for p in r.placements] == [300, 500, 200, 600]


def test_worst_fit_fails_last_request():
    assert allocate("worst", PARTS, REQS).failed == 1


def test_memory_is_conserved():
    for s in ("first", "best", "worst"):
        r = allocate(s, PARTS, REQS)
        used = sum(p.size for p in r.placements if p.placed)
        assert used + r.free_total == sum(PARTS)


def test_exact_fit_removes_hole():
    r = allocate("first", [10], [10])
    assert r.holes == [] and r.free_total == 0


def test_request_bigger_than_any_hole():
    r = allocate("best", [5, 5], [6])
    assert r.failed == 1 and r.external_fragmentation_failures == 1


def test_request_bigger_than_all_memory_is_not_fragmentation():
    r = allocate("best", [5, 5], [11])
    assert r.failed == 1 and r.external_fragmentation_failures == 0


@pytest.mark.parametrize("data", [
    {"partitions": [], "requests": [1]},
    {"partitions": [10], "requests": []},
    {"partitions": [0], "requests": [1]},
    {"partitions": [10], "requests": [-5]},
    {"partitions": [10]},
    "text",
])
def test_invalid_allocation_input(data):
    with pytest.raises(InvalidInputError):
        parse_allocation_input(data)


def test_unknown_strategy():
    with pytest.raises(InvalidInputError, match="unknown strategy"):
        allocate("random", [10], [1])
