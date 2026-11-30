from __future__ import annotations

import os
import signal
import sys

from core.cancel import request_stop
from core.dashboard import shutdown_dashboard
from production.dji_stage import cleanup_staging
from production.run import main

_CONSOLE_HANDLER = None


def _install_console_ctrl_handler() -> None:
    """Stop reliably even when the main thread is blocked in a pool.

    Python's Ctrl+C handler runs on the main thread; a batch main thread
    waiting in ThreadPoolExecutor/as_completed can miss or defer it while
    an encoder child keeps running (observed: Ctrl+C appeared to do
    nothing).  A Windows console control handler runs on its own thread,
    kills the registered children and exits the process immediately.
    """
    global _CONSOLE_HANDLER
    if sys.platform != "win32":
        return
    try:
        import ctypes
        from ctypes import wintypes

        handler_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.DWORD)

        def _handler(ctrl_type: int) -> bool:
            if ctrl_type in (0, 1):        # CTRL_C_EVENT / CTRL_BREAK_EVENT
                try:
                    request_stop()
                except Exception:          # noqa: BLE001
                    pass
                try:
                    shutdown_dashboard()
                except Exception:          # noqa: BLE001
                    pass
                try:
                    cleanup_staging()
                except Exception:          # noqa: BLE001
                    pass
                os._exit(130)
            return False

        _CONSOLE_HANDLER = handler_type(_handler)
        ctypes.windll.kernel32.SetConsoleCtrlHandler(_CONSOLE_HANDLER, True)
    except Exception:                      # noqa: BLE001
        _CONSOLE_HANDLER = None


def _sigbreak_to_interrupt(_signum, _frame):  # noqa: ARG001
    """Ctrl+Break must behave like Ctrl+C (some consoles send this)."""
    raise KeyboardInterrupt


if __name__ == "__main__":
    if hasattr(signal, "SIGBREAK"):
        try:
            signal.signal(signal.SIGBREAK, _sigbreak_to_interrupt)
        except (OSError, ValueError):
            pass
    _install_console_ctrl_handler()
    _exit_code = 1
    _interrupted = False
    try:
        _exit_code = main()
    except KeyboardInterrupt:
        _exit_code = 130
        _interrupted = True
    finally:
        if _interrupted:
            # Kill child encoders/ffmpeg/etc. before touching the console so
            # no orphan process keeps writing after Ctrl+C.
            try:
                request_stop()
            except Exception:                  # noqa: BLE001
                pass
        try:
            shutdown_dashboard()
        except Exception:                      # noqa: BLE001
            pass
        try:
            cleanup_staging()
        except Exception:                      # noqa: BLE001
            pass
    if _interrupted:
        # Non-daemon worker threads may still be blocked on a pipe or a
        # ThreadPoolExecutor join; do not let them keep the process alive.
        os._exit(130)
    sys.exit(_exit_code)
