"""Progress dashboard: shared status registry + JSON writer.

The worker side (main batch) updates a per-file status registry; a
background thread snapshots it to a JSON file every 1.5s. A separate
console window (`python -m core.dashboard_ui <json>`) renders it in
nvidia-smi style. --headless skips the window but still writes the
JSON file (cheap, useful for unattended monitoring).
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any


class DashboardStatus:
    def __init__(self, json_path: Path | None) -> None:
        self.json_path = json_path
        self.rows: dict[str, dict[str, Any]] = {}
        self._lock = threading.Lock()
        self._finished = False
        self._writer: threading.Thread | None = None
        if json_path is not None:
            json_path.parent.mkdir(parents=True, exist_ok=True)
            self._writer = threading.Thread(
                target=self._write_loop, daemon=True
            )
            self._writer.start()

    # -- worker side ---------------------------------------------------

    def admit(self, src, preset: str, backend: str) -> None:
        """Create a queued row at admission time (B2).

        The scheduler admits every source before any worker starts, so the
        dashboard shows the whole queued population instead of only the files
        that happen to be in the current wave.

        ``admitted`` is the queue-entry timestamp.  ``started`` stays ``None``
        until a worker actually begins this source: using the admission time
        as ``started`` made every task's elapsed time include its queue wait
        and made all rows share one start timestamp.
        """
        with self._lock:
            key = str(src)
            if key in self.rows:
                return
            self.rows[key] = {
                "source": str(src),
                "name": Path(str(src)).name,
                "preset": preset,
                "backend": backend,
                "status": "queued",
                "detail": "",
                "frames": 0,
                "total_frames": 0,
                "fps": 0.0,
                "admitted": time.time(),
                "started": None,
                "elapsed": None,
                "queue_sec": None,
            }

    def start(self, src, preset: str, backend: str) -> None:
        """Mark the real worker start of one source.

        Called by the worker immediately before probing/encoding, not by the
        scheduler when the file enters the queue.  Queue time is retained as
        ``queue_sec``; ``elapsed`` is measured from this timestamp.
        """
        with self._lock:
            key = str(src)
            now = time.time()
            row = self.rows.get(key)
            if row is None:
                row = {
                    "source": str(src),
                    "name": Path(str(src)).name,
                    "preset": preset,
                    "backend": backend,
                    "status": "queued",
                    "detail": "",
                    "frames": 0,
                    "total_frames": 0,
                    "fps": 0.0,
                    "admitted": now,
                    "started": None,
                    "elapsed": None,
                    "queue_sec": None,
                }
                self.rows[key] = row
            row["preset"] = preset
            row["backend"] = backend
            if row.get("started") is None:
                row["started"] = now
                admitted = row.get("admitted")
                row["queue_sec"] = (
                    round(now - admitted, 1)
                    if isinstance(admitted, (int, float))
                    else None
                )

    def update(
        self,
        src,
        status: str,
        detail: str = "",
        frames: int = 0,
        fps: float = 0.0,
        total_frames: int = 0,
    ) -> None:
        with self._lock:
            row = self.rows.get(str(src))
            if row is None:
                return
            if status:
                row["status"] = status
            if detail:
                row["detail"] = detail
            if frames:
                row["frames"] = frames
            if fps:
                row["fps"] = fps
            if total_frames:
                row["total_frames"] = int(total_frames)
            started = row.get("started")
            if isinstance(started, (int, float)):
                row["elapsed"] = round(time.time() - started, 1)

    def finish(self, src, result: str) -> None:
        with self._lock:
            row = self.rows.get(str(src))
            if row is None:
                return
            now = time.time()
            row["status"] = result
            row["detail"] = ""
            if result == "done" and row.get("total_frames"):
                row["frames"] = int(row["total_frames"])
            started = row.get("started")
            if isinstance(started, (int, float)):
                row["elapsed"] = round(now - started, 1)
            else:
                # Never started (e.g. an admission that was cancelled before
                # a worker picked it up): there is no encode time to report.
                row["elapsed"] = None
            admitted = row.get("admitted")
            if isinstance(started, (int, float)) and isinstance(
                admitted, (int, float)
            ):
                row["queue_sec"] = round(started - admitted, 1)

    def set_meta(self, meta: dict[str, Any]) -> None:
        with self._lock:
            self._meta = dict(meta)

    def mark_finished(self) -> None:
        with self._lock:
            self._finished = True
        if self._writer is not None:
            self._writer.join(timeout=5)
        self._snapshot()

    # -- writer side ---------------------------------------------------

    def _snapshot(self) -> None:
        if self.json_path is None:
            return
        with self._lock:
            data = {
                "meta": getattr(self, "_meta", {}),
                "finished": self._finished,
                "timestamp": time.strftime("%H:%M:%S"),
                "rows": list(self.rows.values()),
            }
        tmp = self.json_path.with_name(self.json_path.name + ".tmp")
        try:
            tmp.write_text(
                json.dumps(data, ensure_ascii=False, indent=1),
                encoding="utf-8",
            )
            tmp.replace(self.json_path)
        except OSError:
            pass

    def _write_loop(self) -> None:
        while not self._finished:
            self._snapshot()
            time.sleep(1.5)
        self._snapshot()


_DASHBOARD_PROCS: list[subprocess.Popen] = []


def spawn_dashboard(json_path: Path, script_dir: Path):
    """Open the nvidia-smi style dashboard in a separate console."""
    try:
        # 不要重定向 std 句柄: CREATE_NEW_CONSOLE 下只要给 stdin/stdout/stderr
        # 任一 DEVNULL/PIPE, Windows 就会让子进程继承非控制台句柄, 看板把
        # ANSI 输出写进 NUL, 新控制台窗口看起来"完全没有输出"。全部继承时
        # 子进程拿到的是新控制台自己的句柄 (实测 GetConsoleMode 成功)。
        proc = subprocess.Popen(
            [sys.executable, "-m", "core.dashboard_ui", str(json_path),
             "--parent-pid", str(os.getpid())],
            cwd=str(script_dir),
            creationflags=subprocess.CREATE_NEW_CONSOLE,
        )
        _DASHBOARD_PROCS.append(proc)
        return proc
    except OSError:
        return None


def shutdown_dashboard() -> None:
    """Close dashboard consoles started by this process.

    The dashboard runs in a separate console created with
    CREATE_NEW_CONSOLE, so a Ctrl+C sent to the main console does not reach
    it.  The top-level entry point calls this in a finally block; the
    dashboard also watches --parent-pid as a backstop if the parent is
    killed without unwinding.
    """
    procs, _DASHBOARD_PROCS[:] = list(_DASHBOARD_PROCS), []
    for proc in procs:
        try:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    proc.kill()
        except OSError:
            pass


# ---------------------------------------------------------------------------
# 默认后端选择 (v0.6.2): 未指定 --encoder 时按能力优先 NVENC -> QSV -> x265
# ---------------------------------------------------------------------------

# Priority order for the automatic default backend. AV1 entries are
# deliberately absent: auto-selection must not silently change the codec.
