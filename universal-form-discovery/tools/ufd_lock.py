"""Let one process at a time read, change and save a shared file. Standard library only.

The system frees the lock if the process dies, so an abandoned lock file never blocks anyone. It protects
processes of one machine. Do not trust it on a network folder.
"""
from __future__ import annotations

import contextlib
import os
import time
from pathlib import Path

try:
    import fcntl
except ImportError:  # Windows
    fcntl = None
    import msvcrt


@contextlib.contextmanager
def exclusive(target: str | Path, seconds: float = 60.0):
    """Hold `.NAME.lock` beside the target. Raise TimeoutError, an OSError, if others keep it too long."""
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + seconds
    handle = os.open(target.parent / f".{target.name}.lock", os.O_RDWR | os.O_CREAT, 0o666)
    try:
        while True:
            try:
                if fcntl:
                    fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                else:
                    msvcrt.locking(handle, msvcrt.LK_NBLCK, 1)
                break
            except OSError as error:
                if time.monotonic() > deadline:
                    raise TimeoutError(f"another process is still changing {target}") from error
                time.sleep(0.02)
        try:
            yield
        finally:
            if fcntl:
                fcntl.flock(handle, fcntl.LOCK_UN)
            else:
                os.lseek(handle, 0, os.SEEK_SET)
                msvcrt.locking(handle, msvcrt.LK_UNLCK, 1)
    finally:
        os.close(handle)


def replace(source: str | Path, target: str | Path, seconds: float = 5.0) -> None:
    """os.replace, trying again on Windows while a reader or an antivirus holds the target open."""
    deadline = time.monotonic() + seconds
    while True:
        try:
            os.replace(source, target)
            return
        except PermissionError:
            if fcntl or time.monotonic() > deadline:
                raise
            time.sleep(0.02)
