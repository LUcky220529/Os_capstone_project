"""File loading, exception handling and activity logging."""
import json

import pytest

from osim import analysis
from osim.common import (DataFileError, InvalidInputError, get_logger, load_json, require_int,
                         require_int_list)
from osim.scheduler import parse_workload

DATA_OK = {"processes": [{"pid": "A", "arrival": 0, "burst": 2}]}


def test_load_valid_json(tmp_path):
    f = tmp_path / "ok.json"
    f.write_text(json.dumps(DATA_OK))
    assert load_json(f) == DATA_OK


def test_missing_file():
    with pytest.raises(DataFileError, match="not found"):
        load_json("definitely/not/here.json")


def test_malformed_json_reports_line(tmp_path):
    f = tmp_path / "bad.json"
    f.write_text('{"a": [1, 2,\n')
    with pytest.raises(DataFileError, match="not valid JSON"):
        load_json(f)


def test_binary_garbage(tmp_path):
    f = tmp_path / "bin.json"
    f.write_bytes(b"\xff\xfe\x00\x01")
    with pytest.raises(DataFileError):
        load_json(f)


def test_directory_instead_of_file(tmp_path):
    with pytest.raises(DataFileError):
        load_json(tmp_path)


@pytest.mark.parametrize("value", [None, [], {}, 1.5, True, "1.5", "", "abc"])
def test_require_int_rejects(value):
    with pytest.raises(InvalidInputError):
        require_int(value, "x")


@pytest.mark.parametrize("value, expected", [(5, 5), ("7", 7), (" 8 ", 8), ("+3", 3), (0, 0)])
def test_require_int_accepts(value, expected):
    assert require_int(value, "x") == expected


def test_require_int_bounds_inclusive():
    assert require_int(1, "x", 1, 1) == 1
    with pytest.raises(InvalidInputError):
        require_int(2, "x", 1, 1)


def test_require_int_list_length_limits():
    with pytest.raises(InvalidInputError, match="at least"):
        require_int_list([], "xs")
    with pytest.raises(InvalidInputError, match="limit"):
        require_int_list([1, 2, 3], "xs", max_len=2)


def test_sample_invalid_files_are_rejected():
    with pytest.raises(InvalidInputError):
        parse_workload(load_json("data/invalid/bad_processes.json"))
    with pytest.raises(DataFileError):
        load_json("data/invalid/malformed.json")


def test_activity_log_is_written(isolated_log):
    parse_workload(DATA_OK)
    from osim.scheduler import fcfs, parse_processes
    fcfs(parse_processes(DATA_OK["processes"]))
    text = isolated_log.read_text()
    assert "FCFS finished" in text and "INFO" in text


def test_log_lines_have_timestamp_level_module(isolated_log):
    get_logger().warning("hello")
    line = isolated_log.read_text().strip().splitlines()[-1]
    assert line.count(" | ") == 3 and "WARNING" in line and line[:4].isdigit()


def test_full_analysis_writes_all_evidence(tmp_path):
    result = analysis.run_full_analysis(tmp_path)
    for name in ("scheduling_gantt.png", "scheduling_metrics.png", "page_faults.png", "belady.png",
                 "allocation.png", "banker_safety.png", "disk.png", "disk_paths.png"):
        assert (tmp_path / "charts" / name).stat().st_size > 1000
    assert (tmp_path / "tables" / "scheduling_comparison.csv").exists()
    assert (tmp_path / "results.json").exists()
    assert len(result["observations"]) >= 6
    assert result["paging"]["faults"] == {"FIFO": 15, "LRU": 12, "OPT": 9}
