#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""nvidia-smi 风格整体进度看板 (独立控制台窗口).

由主程序在非 headless 模式下以新控制台启动:
    python -m core.dashboard_ui <dashboard.json 路径>

每 1.5s 读取一次状态 JSON 并重绘; 状态 finished=true 时打印终局并退出。
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

CLEAR = "\033[H\033[2J"
HIDE = "\033[?25l"
SHOW = "\033[?25h"

#: The queue can contain thousands of files.  The window only shows the
#: first rows; the remainder is summarized as an ellipsis line so the
#: dashboard stays readable and does not scroll the current work off screen.
MAX_VISIBLE_ROWS = 20

#: A file whose row has one of these statuses is finished.  Everything
#: else is still queued/running and must stay in the visible window.
TERMINAL_STATUSES = frozenset({
    "done", "failed", "skipped", "dry-run", "cancelled", "interrupted",
})


def _bar(ratio: float, width: int = 18) -> str:
    ratio = max(0.0, min(1.0, ratio))
    filled = int(round(ratio * width))
    return "#" * filled + "." * (width - filled)


def render(data: dict) -> None:
    meta = data.get("meta", {})
    rows = data.get("rows", [])
    lines: list[str] = []
    lines.append(CLEAR)
    lines.append("=" * 96)
    lines.append(
        f" 1KeyTranscoder 进度看板        {data.get('timestamp', '')}"
    )
    lines.append("=" * 96)
    lines.append(
        f" Encoder : {meta.get('encoders', '-')}   "
        f"Preset  : {meta.get('preset', '-')}   "
        f"Check   : {meta.get('check', '-')}   "
        f"Files   : {meta.get('total', 0)}"
    )
    lines.append(
        f" GPU     : {meta.get('gpu', '-')}"
    )
    lines.append("-" * 96)
    lines.append(
        f" {'FILE':<26} {'BACKEND':<7} {'STATUS':<13} "
        f"{'PROGRESS':<21} {'SPEED':>9} {'TIME':>7}"
    )
    lines.append("-" * 96)
    # Auto-scroll: keep the currently running file(s) in view instead of
    # always showing the first MAX_VISIBLE_ROWS rows.  A queue can hold
    # thousands of files; with a fixed head window the later files never
    # appeared once the first page finished (the reported defect).
    active_idx = [
        i for i, row in enumerate(rows)
        if row.get("status") not in TERMINAL_STATUSES
    ]
    total = len(rows)
    if active_idx:
        start = max(0, active_idx[0] - 2)
        if active_idx[-1] - start + 1 > MAX_VISIBLE_ROWS:
            start = active_idx[0]
        start = min(start, max(0, total - MAX_VISIBLE_ROWS))
    else:
        start = max(0, total - MAX_VISIBLE_ROWS)
    end = min(total, start + MAX_VISIBLE_ROWS)
    above = start
    below = total - end
    if total > 0:
        lines.append(
            f" 文件窗口 {start + 1}-{end} / {total}"
            + ("（自动跟随当前进行中文件）" if active_idx else "（全部完成）")
        )
    if above:
        lines.append(f" ... 上方 {above} 个已完成/排队文件已省略")
    for row in rows[start:end]:
        name = row.get("name", "")[:25]
        backend = row.get("backend", "-")[:6]
        status = row.get("status", "-")[:12]
        frames = int(row.get("frames") or 0)
        total_frames = int(row.get("total_frames") or 0)
        elapsed = row.get("elapsed")
        if frames > 0:
            progress = (
                f"{frames:,} / {total_frames:,} frames"
                if total_frames > 0 else f"{frames:,} frames"
            )[:22]
            fps = float(row.get("fps") or 0.0)
            if fps <= 0 and isinstance(elapsed, (int, float)) and elapsed > 0:
                fps = frames / elapsed
            speed = f"{fps:.1f} fps" if fps > 0 else "-"
        else:
            progress = row.get("detail", "")[:22]
            speed = "-"
        time_s = f"{elapsed:.0f}s" if elapsed is not None else ""
        lines.append(
            f" {name:<26} {backend:<7} {status:<13} {progress:<22} "
            f"{speed:>9} {time_s:>7}"
        )
    if below:
        lines.append(
            f" ... 下方还有 {below} 个文件未完成"
        )
    lines.append("-" * 96)
    counts: dict[str, int] = {}
    for row in rows:
        s = row.get("status", "?")
        counts[s] = counts.get(s, 0) + 1
    lines.append(
        " " + "  ".join(f"{k}={v}" for k, v in sorted(counts.items()))
        + ("   |   " + "FINISHED" if data.get("finished") else "")
    )
    lines.append("=" * 96)
    sys.stdout.write(HIDE + "\n".join(lines) + "\n")
    sys.stdout.flush()


def _pid_alive(pid: int) -> bool:
    """Return whether *pid* is still running.

    Used as a backstop for the case where the parent console is killed
    without running its finally block.  On Windows the child dashboard is
    in its own console, so it does not receive the parent's Ctrl+C event;
    checking the parent PID is what makes the window close in that case.
    """
    if pid <= 0:
        return True
    if sys.platform == "win32":
        try:
            import ctypes
            from ctypes import wintypes

            kernel32 = ctypes.windll.kernel32
            kernel32.OpenProcess.argtypes = [
                wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
            kernel32.OpenProcess.restype = wintypes.HANDLE
            kernel32.GetExitCodeProcess.argtypes = [
                wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
            kernel32.GetExitCodeProcess.restype = wintypes.BOOL
            kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
            kernel32.CloseHandle.restype = wintypes.BOOL
            # SYNCHRONIZE | PROCESS_QUERY_LIMITED_INFORMATION
            handle = kernel32.OpenProcess(0x00100000 | 0x1000, False, pid)
            if not handle:
                return False
            try:
                code = wintypes.DWORD()
                if not kernel32.GetExitCodeProcess(
                        handle, ctypes.byref(code)):
                    return False
                return code.value == 259  # STILL_ACTIVE
            finally:
                kernel32.CloseHandle(handle)
        except Exception:  # noqa: BLE001 - best-effort monitor
            return True
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def _enable_windows_vt() -> None:
    """Enable ANSI/VT redraw in a freshly created Windows console."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-11)      # STD_OUTPUT_HANDLE
        mode = ctypes.c_uint()
        if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            # ENABLE_VIRTUAL_TERMINAL_PROCESSING = 0x0004
            kernel32.SetConsoleMode(handle, mode.value | 0x0004)
    except Exception:                                  # noqa: BLE001
        pass


def main() -> int:
    _enable_windows_vt()
    ap = argparse.ArgumentParser(add_help=False)
    ap.add_argument("json_path", nargs="?")
    ap.add_argument("--parent-pid", type=int, default=0)
    args, _unknown = ap.parse_known_args()
    if not args.json_path:
        print("usage: python -m core.dashboard_ui <json_path> "
              "[--parent-pid PID]")
        return 2
    path = Path(args.json_path)
    parent_pid = args.parent_pid
    print(f"[dashboard] watching {path} "
          f"(Ctrl+C to close this window; parent pid={parent_pid or '-'})")
    try:
        while True:
            if parent_pid and not _pid_alive(parent_pid):
                break
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                time.sleep(1.0)
                continue
            render(data)
            if data.get("finished"):
                time.sleep(2.0)
                break
            time.sleep(1.5)
    except KeyboardInterrupt:
        pass
    finally:
        sys.stdout.write(SHOW)
        sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
