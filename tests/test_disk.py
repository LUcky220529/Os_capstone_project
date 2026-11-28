"""Disk-scheduling tests (textbook queue: 98 183 37 122 14 124 65 67, head 53, 200 cylinders)."""
import pytest

from osim.common import InvalidInputError
from osim.disk import parse_disk_input, run_all, schedule

Q = [98, 183, 37, 122, 14, 124, 65, 67]


@pytest.mark.parametrize("algo, direction, total", [
    ("FCFS", "up", 640),
    ("SSTF", "up", 236),
    ("SCAN", "up", 331),
    ("SCAN", "down", 236),
    ("C-SCAN", "up", 382),
    ("LOOK", "up", 299),
    ("LOOK", "down", 208),
    ("C-LOOK", "up", 322),
])
def test_known_totals(algo, direction, total):
    assert schedule(algo, Q, 53, 200, direction).total_movement == total


def test_cscan_jump_can_be_excluded():
    assert schedule("C-SCAN", Q, 53, 200, "up", count_jump=False).total_movement == 183


def test_every_request_served_exactly_once():
    for r in run_all(Q, 53, 200, "up"):
        assert sorted(r.service_order) == sorted(Q)


def test_sstf_order():
    assert schedule("SSTF", Q, 53).service_order == [65, 67, 37, 14, 98, 122, 124, 183]


def test_head_on_a_request_costs_nothing():
    assert schedule("FCFS", [50], 50).total_movement == 0


def test_boundary_cylinders():
    assert schedule("SCAN", [0, 199], 100, 200, "up").total_movement == (199 - 100) + (199 - 0)


def test_single_request_at_head_every_algorithm():
    # Only SCAN/C-SCAN travel on to the disk edge (cylinder 19) even with nothing left to serve.
    totals = {r.algorithm: r.total_movement for r in run_all([10], 10, 20)}
    assert totals == {"FCFS": 0, "SSTF": 0, "SCAN": 9, "C-SCAN": 28, "LOOK": 0, "C-LOOK": 0}


def test_duplicate_requests_allowed():
    assert schedule("FCFS", [5, 5, 5], 5).total_movement == 0


def test_cscan_down_mirrors_up():
    assert schedule("C-SCAN", Q, 53, 200, "down").service_order == [37, 14, 183, 124, 122, 98, 67, 65]


# ---- invalid input --------------------------------------------------------
@pytest.mark.parametrize("kwargs, text", [
    (dict(requests=[250], head=10, disk_size=200), "<="),
    (dict(requests=[-1], head=10, disk_size=200), ">= 0"),
    (dict(requests=[5], head=200, disk_size=200), "head"),
    (dict(requests=[5], head=-1, disk_size=200), "head"),
    (dict(requests=[], head=5, disk_size=200), "at least"),
    (dict(requests=[5], head=5, disk_size=1), "disk_size"),
    (dict(requests=["x"], head=5, disk_size=200), "integer"),
    (dict(requests=[5], head=5, disk_size=200, direction="sideways"), "direction"),
])
def test_invalid_disk_input(kwargs, text):
    with pytest.raises(InvalidInputError, match=text):
        schedule("SCAN", **kwargs)


def test_unknown_algorithm():
    with pytest.raises(InvalidInputError, match="unknown disk algorithm"):
        schedule("ELEVATOR", [1], 0)


def test_parse_disk_input_defaults_and_errors():
    info = parse_disk_input({"requests": [1, 2]})
    assert info["disk_size"] == 200 and info["head"] == 0 and info["direction"] == "up"
    with pytest.raises(InvalidInputError):
        parse_disk_input({"head": 3})
