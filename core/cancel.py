"""Process-wide cancellation for Ctrl+C / explicit stop.

Python's KeyboardInterrupt is delivered to the main thread only.  The batch
pipeline runs encoder child processes from worker threads, so a plain
``except KeyboardInterrupt`` in the batch loop would only be reached after the
one act that actually stops the work:

* every long-running child process registers itself here;
* the main-thread handler calls :func:`request_stop`, which sets an event and
  terminates/kills every registered child;
* encoder loops also poll :func:`is_stopped` and abort quickly.

The top-level entry point finishes with ``os._exit(130)`` on KeyboardInterrupt
once dashboard/staging cleanup has run, so a worker thread that is blocked on a
pipe (or a ThreadPoolExecutor that would otherwise join it) cannot keep the
process alive after the user pressed Ctrl+C.
"""

from __future__ import annotations

import subprocess
import threading
from concurrent.futures import ThreadPoolExecutor

_stop = threading.Event()
_lock = threading.Lock()
_procs: dict[int, subprocess.Popen] = {}


def register_process(proc: subprocess.Popen) -> None:
    with _lock:
        _procs[id(proc)] = proc


def unregister_process(proc: subprocess.Popen) -> None:
    with _lock:
        _procs.pop(id(proc), None)


def is_stopped() -> bool:
    return _stop.is_set()


def check_stopped() -> None:
    """Raise KeyboardInterrupt inside a worker loop after Ctrl+C."""
    if _stop.is_set():
        raise KeyboardInterrupt


def reset() -> None:
    """Test/run-boundary reset (a new batch in one process)."""
    _stop.clear()
    with _lock:
        _procs.clear()


def request_stop() -> int:
    """Stop all registered children; returns the number of processes signalled.

    Called from the main thread's KeyboardInterrupt handler and from batch
    pools that catch KeyboardInterrupt before unwinding.  Idempotent.
    """
    _stop.set()
    with _lock:
        procs = list(_procs.values())
        _procs.clear()
    for proc in procs:
        try:
            if proc.poll() is None:
                proc.kill()
        except OSError:
            pass
    return len(procs)


class CancelableThreadPoolExecutor(ThreadPoolExecutor):
    """ThreadPoolExecutor that never blocks Ctrl+C on worker threads.

    ``ThreadPoolExecutor.__exit__`` calls ``shutdown(wait=True)``; on a
    KeyboardInterrupt that waits for every in-flight encoder (which is exactly
    the "Ctrl+C does nothing" defect).  Here an interrupt first kills the
    registered child processes (so workers return promptly) and then shuts the
    pool down without waiting; the top-level entry point force-exits.
    """

    def __exit__(self, exc_type, exc, tb):  # noqa: D401
        if exc_type is not None and issubclass(exc_type, KeyboardInterrupt):
            request_stop()
            self.shutdown(wait=False, cancel_futures=True)
            return False
        return super().__exit__(exc_type, exc, tb)
