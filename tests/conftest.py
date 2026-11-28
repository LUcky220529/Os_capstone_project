import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


@pytest.fixture(autouse=True)
def isolated_log(tmp_path, monkeypatch):
    """Send the activity log of every test to a temp file, never the real log."""
    monkeypatch.setenv("OSIM_LOG_FILE", str(tmp_path / "test.log"))
    yield tmp_path / "test.log"
