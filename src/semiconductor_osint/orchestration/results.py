"""Durable reading and writing of small JSON orchestration results."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any


class ResultReadError(Exception):
    """Base class for failures to read a complete JSON result."""

    def __init__(self, path: Path, message: str) -> None:
        self.path = path
        super().__init__(f"{message}: {path}")


class MissingResultError(ResultReadError):
    """The requested result does not exist."""


class EmptyResultError(ResultReadError):
    """The requested result exists but contains no JSON value."""


class InvalidResultError(ResultReadError):
    """The requested result is not valid JSON."""

    def __init__(self, path: Path, cause: json.JSONDecodeError) -> None:
        self.cause = cause
        super().__init__(path, f"invalid JSON result ({cause.msg})")


class TruncatedResultError(InvalidResultError):
    """The requested result appears to end before its JSON value is complete."""


class InvalidEncodingResultError(ResultReadError):
    """The requested result is not valid UTF-8 JSON text."""

    def __init__(self, path: Path, cause: UnicodeDecodeError) -> None:
        self.cause = cause
        super().__init__(path, "result is not valid UTF-8")


class ResultIOError(ResultReadError):
    """The requested result could not be read from storage."""

    def __init__(self, path: Path, cause: OSError) -> None:
        self.cause = cause
        super().__init__(path, f"could not read result ({cause})")


def write_json_atomic(path: str | os.PathLike[str], obj: Any) -> None:
    """Serialize *obj* and atomically replace *path* with the complete JSON.

    The temporary file is created beside the target so ``os.replace`` cannot
    cross filesystem boundaries.  Serialization happens before touching the
    filesystem, and a failed write or replace removes only the temporary file.
    """

    target = Path(path)
    payload = json.dumps(obj, ensure_ascii=False, indent=2) + "\n"
    target.parent.mkdir(parents=True, exist_ok=True)

    descriptor, temporary_name = tempfile.mkstemp(
        dir=target.parent,
        prefix=f".{target.name}.",
        suffix=".tmp",
    )
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, target)
    except BaseException:
        # Closing the fd is the context manager's responsibility once fdopen
        # succeeds.  If fdopen itself failed, close the raw descriptor here.
        try:
            os.close(descriptor)
        except OSError:
            pass
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass
        raise


def _looks_truncated(error: json.JSONDecodeError, text: str) -> bool:
    stripped = text.rstrip()
    if error.msg.startswith("Unterminated string"):
        return True
    if error.pos >= len(stripped):
        return True
    if error.pos == len(stripped) - 1 and stripped[-1:] in "[{,:":
        return True
    return False


def read_json_result(path: str | os.PathLike[str]) -> Any:
    """Read a complete JSON result or raise a typed :class:`ResultReadError`."""

    result_path = Path(path)
    try:
        text = result_path.read_text(encoding="utf-8")
    except FileNotFoundError as error:
        raise MissingResultError(result_path, "result is missing") from error
    except UnicodeDecodeError as error:
        raise InvalidEncodingResultError(result_path, error) from error
    except OSError as error:
        raise ResultIOError(result_path, error) from error

    if not text.strip():
        raise EmptyResultError(result_path, "result is empty")

    try:
        return json.loads(text)
    except json.JSONDecodeError as error:
        error_type = TruncatedResultError if _looks_truncated(error, text) else InvalidResultError
        raise error_type(result_path, error) from error
