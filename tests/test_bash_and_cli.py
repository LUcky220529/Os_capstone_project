"""Bash integration and end-to-end command-line behaviour."""
import subprocess
import sys
from pathlib import Path

import pytest

from osim import bashbridge
from osim.common import BashBridgeError, InvalidInputError

ROOT = Path(__file__).resolve().parent.parent


def cli(*args, stdin=None):
    return subprocess.run([sys.executable, str(ROOT / "main.py"), *args], input=stdin,
                          capture_output=True, text=True, cwd=ROOT, timeout=60)


# ---- Bash helpers ---------------------------------------------------------
def test_sysinfo_keys():
    info = bashbridge.system_summary()
    assert {"hostname", "kernel", "cpu_count", "mem_total_mb"} <= set(info)
    assert int(info["cpu_count"]) >= 1


def test_genrefs_is_reproducible_and_in_range():
    a = bashbridge.generate_reference_string(42, 25, 9)
    assert a == bashbridge.generate_reference_string(42, 25, 9)
    assert len(a) == 25 and all(0 <= x <= 9 for x in a)
    assert a != bashbridge.generate_reference_string(43, 25, 9)


@pytest.mark.parametrize("args", [(-1, 5, 5), (1, 0, 5), (1, 1001, 5), (1, 5, 10000), ("a", 5, 5)])
def test_genrefs_rejects_bad_arguments(args):
    with pytest.raises(InvalidInputError):
        bashbridge.generate_reference_string(*args)


def test_script_itself_rejects_bad_arguments():
    with pytest.raises(BashBridgeError, match="exit code 2"):
        bashbridge.run_script("gen_refs.sh", "x", "1", "1")


def test_shell_injection_is_not_possible():
    with pytest.raises(InvalidInputError):
        bashbridge.generate_reference_string("1; touch /tmp/pwned", 5, 5)


def test_missing_script():
    with pytest.raises(BashBridgeError, match="not found"):
        bashbridge.run_script("nope.sh")


def test_parse_snapshot_skips_malformed_lines():
    rows = bashbridge.parse_snapshot("10,0,2048,5,bash\nbroken line\n11,x,1,1,y\n12,-5,4096,9,python\n")
    assert [r["pid"] for r in rows] == [10, 12]


def test_snapshot_mapping_rules():
    rows = bashbridge.parse_snapshot("1,0,20480,100,old\n2,19,512000,10,new\n")
    procs = bashbridge.snapshot_to_processes(rows)
    assert [p.arrival for p in procs] == [0, 1]                 # oldest first
    assert procs[0].burst == 2 and procs[1].burst == 20          # 1 + rss//20480, capped at 20
    assert procs[0].priority == 4 and procs[1].priority == 7     # nice 0 -> 4, nice 19 -> 7


def test_empty_snapshot_rejected():
    with pytest.raises(BashBridgeError):
        bashbridge.snapshot_to_processes([])


def test_live_snapshot_runs():
    rows, procs = bashbridge.live_processes(3)
    assert 1 <= len(procs) <= 3


def test_log_summary_script(tmp_path):
    log = tmp_path / "l.log"
    log.write_text("2026-01-01 00:00:00,000 | INFO    | disk       | a\n"
                   "2026-01-01 00:00:01,000 | WARNING | deadlock   | b\n")
    out = bashbridge.log_summary(str(log))
    assert "Total entries: 2" in out and "WARNING" in out and "deadlock" in out


def test_log_summary_missing_file(tmp_path):
    with pytest.raises(BashBridgeError, match="exit code 4"):
        bashbridge.log_summary(str(tmp_path / "none.log"))


# ---- CLI end to end -------------------------------------------------------
@pytest.mark.parametrize("cmd", ["sched", "pages", "alloc", "banker", "detect", "disk", "sysinfo"])
def test_every_subcommand_succeeds(cmd):
    r = cli(cmd)
    assert r.returncode == 0 and r.stdout.strip() and not r.stderr


@pytest.mark.parametrize("cmd, bad", [
    ("sched", "data/invalid/bad_processes.json"),
    ("banker", "data/invalid/bad_banker.json"),
    ("disk", "data/invalid/bad_disk.json"),
    ("pages", "data/invalid/malformed.json"),
    ("alloc", "data/does_not_exist.json"),
])
def test_bad_files_give_clean_error_and_exit_2(cmd, bad):
    r = cli(cmd, "--file", bad)
    assert r.returncode == 2
    assert "[ERROR]" in r.stderr and "Traceback" not in r.stderr


def test_invalid_numeric_option_is_rejected_cleanly():
    r = cli("sched", "--quantum", "0")
    assert r.returncode == 2 and "quantum" in r.stderr


def test_invalid_banker_request_cleanly_rejected():
    r = cli("banker", "--request", "P1 9 9 9")
    assert r.returncode == 2 and "exceeds its remaining need" in r.stderr


def test_unknown_subcommand_is_argparse_error():
    assert cli("frobnicate").returncode == 2


def test_menu_session_with_errors_and_clean_exit():
    session = "\n".join(["abc", "99", "1", "", "", "6", "", "", "0"]) + "\n"
    r = cli(stdin=session)
    assert r.returncode == 0
    assert "[ERROR] 'abc' is not a menu option" in r.stdout
    assert "Scheduling comparison" in r.stdout and "Disk scheduling comparison" in r.stdout
    assert r.stdout.rstrip().endswith("Goodbye.")


def test_menu_survives_non_numeric_prompt_answer():
    r = cli(stdin="7\nlots\n0\n")
    assert "please enter a whole number" in r.stdout and r.returncode == 0


def test_menu_ends_cleanly_on_eof():
    r = cli(stdin="")
    assert r.returncode == 0 and "Goodbye." in r.stdout


def test_proc_snapshot_handles_bsd_ps_format(tmp_path, monkeypatch):
    """macOS/BSD `ps` prints etime as [[dd-]hh:]mm:ss and uses '-' for missing nice."""
    fixture = tmp_path / "bsd.txt"
    fixture.write_text("  123 0 20480 01:02:03 /usr/sbin/foo\n"
                       "   45 5  1024 2-03:04:05 /Applications/Google Chrome.app/Contents/MacOS/Google Chrome\n"
                       "   77 - 99999 05:09 /sbin/launchd\n")
    monkeypatch.setenv("OSIM_PS_BSD_FIXTURE", str(fixture))
    rows = bashbridge.parse_snapshot(bashbridge.run_script("proc_snapshot.sh", 5))
    assert [r["pid"] for r in rows] == [77, 123, 45]            # sorted by RSS, largest first
    assert rows[0]["etimes"] == 5 * 60 + 9 and rows[0]["nice"] == 0
    assert rows[1]["etimes"] == 3723
    assert rows[2]["etimes"] == 2 * 86400 + 3 * 3600 + 4 * 60 + 5
