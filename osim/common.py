"""Shared helpers: custom exceptions, activity logging, validation, JSON loading."""
from __future__ import annotations

import json
import logging
import os
import tempfile
from pathlib import Path
from typing import Any, Optional

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_LOG = ROOT / "logs" / "activity.log"


# --------------------------------------------------------------------------
# Exceptions: everything the user can trigger with bad input derives from
# OSSimError, so the CLI can print a clean message instead of a traceback.
# --------------------------------------------------------------------------
class OSSimError(Exception):
    """Base class for all expected, user-facing errors."""


class InvalidInputError(OSSimError):
    """A value is missing, out of range, or of the wrong type."""


class DataFileError(OSSimError):
    """An input file is missing, unreadable or not valid JSON."""


class BashBridgeError(OSSimError):
    """A Bash helper script failed or is unavailable."""


# --------------------------------------------------------------------------
# Activity logging (file only, so terminal output stays clean)
# --------------------------------------------------------------------------
def get_logger() -> logging.Logger:
    """Return the shared logger; honours the OSIM_LOG_FILE env variable."""
    logger = logging.getLogger("osim")
    wanted = str(Path(os.environ.get("OSIM_LOG_FILE", DEFAULT_LOG)))
    for handler in list(logger.handlers):
        if getattr(handler, "_osim_path", None) != wanted:
            logger.removeHandler(handler)
            handler.close()
    if not logger.handlers:
        handler: logging.Handler
        try:
            Path(wanted).parent.mkdir(parents=True, exist_ok=True)
            handler = logging.FileHandler(wanted, encoding="utf-8")
        except OSError:
            fallback = Path(tempfile.gettempdir()) / "osim_activity.log"
            try:
                handler = logging.FileHandler(fallback, encoding="utf-8")
            except OSError:
                handler = logging.NullHandler()
        handler._osim_path = wanted  # type: ignore[attr-defined]
        handler.setFormatter(
            logging.Formatter("%(asctime)s | %(levelname)-7s | %(module)-10s | %(message)s")
        )
        logger.addHandler(handler)
    logger.setLevel(logging.DEBUG)
    logger.propagate = False
    return logger


# --------------------------------------------------------------------------
# Validation helpers
# --------------------------------------------------------------------------
def require_int(
    value: Any,
    name: str,
    minimum: Optional[int] = None,
    maximum: Optional[int] = None,
) -> int:
    """Convert *value* to int (ints and digit strings only) and range-check it."""
    if isinstance(value, bool):
        raise InvalidInputError(f"{name} must be an integer, got {value!r}")
    if isinstance(value, str):
        text = value.strip()
        if not text.lstrip("+-").isdigit():
            raise InvalidInputError(f"{name} must be an integer, got {value!r}")
        value = int(text)
    if not isinstance(value, int):
        raise InvalidInputError(f"{name} must be an integer, got {value!r}")
    if minimum is not None and value < minimum:
        raise InvalidInputError(f"{name} must be >= {minimum}, got {value}")
    if maximum is not None and value > maximum:
        raise InvalidInputError(f"{name} must be <= {maximum}, got {value}")
    return value


def require_int_list(
    values: Any,
    name: str,
    minimum: Optional[int] = None,
    maximum: Optional[int] = None,
    min_len: int = 1,
    max_len: Optional[int] = None,
) -> list[int]:
    """Validate a list of integers with element and length limits."""
    if not isinstance(values, (list, tuple)):
        raise InvalidInputError(f"{name} must be a list of integers")
    if len(values) < min_len:
        raise InvalidInputError(f"{name} needs at least {min_len} value(s), got {len(values)}")
    if max_len is not None and len(values) > max_len:
        raise InvalidInputError(f"{name} has {len(values)} values; the limit is {max_len}")
    return [require_int(v, f"{name}[{i}]", minimum, maximum) for i, v in enumerate(values)]


def resolve_path(path: str | os.PathLike) -> Path:
    """Use *path* as given, else try it relative to the project root."""
    candidate = Path(path)
    if candidate.is_file():
        return candidate
    alt = ROOT / candidate
    return alt if alt.is_file() else candidate


def load_json(path: str | os.PathLike) -> Any:
    """Read a JSON file, converting every failure mode into DataFileError."""
    target = resolve_path(path)
    if not target.is_file():
        raise DataFileError(f"File not found: {path}")
    try:
        text = target.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise DataFileError(f"Cannot read {path}: {exc}") from exc
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise DataFileError(
            f"{path} is not valid JSON ({exc.msg} at line {exc.lineno}, column {exc.colno})"
        ) from exc
    get_logger().info("Loaded data file %s", target)
    return data


def require_keys(data: Any, keys: list[str], where: str) -> None:
    """Make sure *data* is a dict containing every key in *keys*."""
    if not isinstance(data, dict):
        raise InvalidInputError(f"{where}: expected a JSON object")
    missing = [k for k in keys if k not in data]
    if missing:
        raise InvalidInputError(f"{where}: missing field(s) {', '.join(missing)}")
