"""Banker's algorithm and deadlock-detection tests."""
import pytest

from osim.common import InvalidInputError
from osim.deadlock import BankerState, detect_deadlock, request_resources, safety_check

BANKER = {
    "available": [3, 3, 2],
    "max": [[7, 5, 3], [3, 2, 2], [9, 0, 2], [2, 2, 2], [4, 3, 3]],
    "allocation": [[0, 1, 0], [2, 0, 0], [3, 0, 2], [2, 1, 1], [0, 0, 2]],
}


@pytest.fixture
def state():
    return BankerState.from_dict(BANKER)


# ---- Banker's: valid scenarios --------------------------------------------
def test_need_matrix(state):
    assert state.need[0] == [7, 4, 3] and state.need[2] == [6, 0, 0]


def test_totals_are_conserved(state):
    assert state.total == [10, 5, 7]


def test_textbook_safe_sequence(state):
    r = safety_check(state)
    assert r.safe and r.sequence == ["P1", "P3", "P4", "P0", "P2"]


def test_request_granted_when_safe(state):
    r = request_resources(state, "P1", [1, 0, 2])
    assert r.granted and r.new_state.available == [2, 3, 0]
    assert state.available == [3, 3, 2]                      # original state untouched


def test_request_waits_when_resources_unavailable(state):
    after = request_resources(state, "P1", [1, 0, 2]).new_state
    assert request_resources(after, "P4", [3, 3, 0]).status == "WAIT_RESOURCES"


def test_request_denied_when_unsafe(state):
    after = request_resources(state, "P1", [1, 0, 2]).new_state
    assert request_resources(after, "P0", [0, 2, 0]).status == "DENIED_UNSAFE"


def test_zero_request_is_granted(state):
    assert request_resources(state, "P0", [0, 0, 0]).granted


def test_unsafe_state_detected():
    unsafe = BankerState.from_dict({
        "available": [0], "max": [[2], [2]], "allocation": [[1], [1]]})
    r = safety_check(unsafe)
    assert not r.safe and set(r.stuck) == {"P0", "P1"}


# ---- Banker's: invalid input ----------------------------------------------
def test_request_above_need_rejected(state):
    with pytest.raises(InvalidInputError, match="exceeds its remaining need"):
        request_resources(state, "P1", [2, 0, 0])


def test_unknown_process(state):
    with pytest.raises(InvalidInputError, match="unknown process"):
        request_resources(state, "P9", [0, 0, 0])


@pytest.mark.parametrize("vec", [[1, 0], [1, 0, 0, 0], [-1, 0, 0], ["a", 0, 0]])
def test_bad_request_vector(state, vec):
    with pytest.raises(InvalidInputError):
        request_resources(state, "P1", vec)


@pytest.mark.parametrize("data, text", [
    ({"available": [1], "max": [[1]]}, "missing"),
    ({"available": [1], "max": [[1]], "allocation": [[2]]}, "maximum claim"),
    ({"available": [1], "max": [[1, 1]], "allocation": [[0, 0]]}, "rows|length|values"),
    ({"available": [-1], "max": [[1]], "allocation": [[0]]}, ">= 0"),
    ({"available": [1], "max": [], "allocation": []}, "non-empty"),
    ({"available": [1], "max": [[1]], "allocation": [[0], [0]]}, "rows"),
    ({"available": [1], "max": [[1], [1]], "allocation": [[0], [0]], "processes": ["A", "A"]}, "unique"),
])
def test_invalid_banker_data(data, text):
    with pytest.raises(InvalidInputError, match=text):
        BankerState.from_dict(data)


# ---- detection -------------------------------------------------------------
ALLOC = [[0, 1, 0], [2, 0, 0], [3, 0, 3], [2, 1, 1], [0, 0, 2]]


def test_detection_no_deadlock():
    req = [[0, 0, 0], [2, 0, 2], [0, 0, 0], [1, 0, 0], [0, 0, 2]]
    r = detect_deadlock([0, 0, 0], ALLOC, req)
    assert not r.has_deadlock and set(r.sequence) == {"P0", "P1", "P2", "P3", "P4"}


def test_detection_finds_deadlock():
    req = [[0, 0, 0], [2, 0, 2], [0, 0, 1], [1, 0, 0], [0, 0, 2]]
    r = detect_deadlock([0, 0, 0], ALLOC, req)
    assert r.deadlocked == ["P1", "P2", "P3", "P4"]


def test_detection_rejects_shape_mismatch():
    with pytest.raises(InvalidInputError):
        detect_deadlock([0, 0, 0], ALLOC, [[0, 0, 0]])
