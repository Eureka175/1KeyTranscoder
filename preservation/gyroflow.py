"""Gyroflow headless consumer validation.

Structural checks (MP4Box/ffprobe) are necessary but not sufficient:
the actual downstream consumer must be able to read the preserved Sony
metadata. Gyroflow's CLI (`--export-metadata 2:<path>`) runs the same
telemetry-parser engine the GUI uses, headless, and dumps the parsed
metadata as JSON — including raw_imu samples, detected camera, lens
info and frame rate.

check() parses BOTH the original source and the final output and
compares what the consumer sees. A structurally perfect file that
Gyroflow cannot read fails here.

CPU guard: Gyroflow's ``--export-metadata`` is a bulk video/telemetry
scan and will drive every logical CPU to 100% at normal priority, which
can make the whole machine (UI included) effectively unusable.  The child
is therefore spawned at BELOW_NORMAL priority with a reduced CPU affinity
mask (default: all logical CPUs except the last two; override with
``KTS_GYROFLOW_AFFINITY`` / ``KTS_GYROFLOW_PRIORITY``).  The whole scan is
slow this way, so a per-export timeout of 3600 s is used
(``KTS_GYROFLOW_TIMEOUT``).  Files above ``KTS_GYROFLOW_MAX_BYTES``
(default 0 = disabled) can still be skipped explicitly when a machine has
to stay fully interactive.  Structural metadata checks cover the whole
file (rtmd/uuid/nrtm stream hashes and compare) independently of this
consumer-side scan.
"""

from __future__ import annotations

import ctypes
import json
from contextlib import suppress
import os
import subprocess
from pathlib import Path
from typing import Any

PASS = "PASS"
FAIL = "FAIL"
SKIPPED = "SKIPPED"

# Full-length camera files (40-80 min, 40-55 GiB) need far more than the
# historical 600 s: Gyroflow reads the whole file and parses every IMU sample.
# Default 1800 s, overridable for slower storage/nodes.
_DEFAULT_TIMEOUT_SEC = 3600


def _timeout_sec() -> int:
    raw = os.environ.get("KTS_GYROFLOW_TIMEOUT")
    if raw:
        try:
            return max(60, int(float(raw)))
        except (TypeError, ValueError):
            pass
    return _DEFAULT_TIMEOUT_SEC


def _max_bytes() -> int:
    """File-size guard for the headless export (bytes); env override."""
    # 0 (default) disables the guard: the full-file export is CPU heavy but
    # memory is not the limiting factor on this machine.  Set e.g.
    # KTS_GYROFLOW_MAX_BYTES=8589934592 to skip files above 8 GiB.
    raw = os.environ.get("KTS_GYROFLOW_MAX_BYTES")
    if raw:
        try:
            return max(0, int(float(raw)))
        except (TypeError, ValueError):
            pass
    return 0


def _force_full() -> bool:
    raw = (os.environ.get("KTS_GYROFLOW_FULL") or "").strip().lower()
    return raw in ("1", "true", "yes", "on")


_CANDIDATES = [
    Path(r"D:\Gyroflow-windows64\Gyroflow.exe"),
    Path(r"C:\Program Files\Gyroflow\Gyroflow.exe"),
]


def find_gyroflow(explicit: Path | None = None) -> Path | None:
    if explicit:
        return explicit if explicit.is_file() else None
    for c in _CANDIDATES:
        if c.is_file():
            return c
    return None


def _affinity_mask() -> int | None:
    """CPU affinity mask for the Gyroflow child (None = leave unrestricted)."""
    raw = os.environ.get("KTS_GYROFLOW_AFFINITY")
    if raw is not None:
        if raw.strip().lower() in ("", "off", "all", "0"):
            return None
        try:
            return int(raw, 0)
        except ValueError:
            return None
    cpus = os.cpu_count() or 4
    if cpus <= 4:
        return None
    # Leave the last two logical CPUs free for the UI/interactive work.
    usable = cpus - 2
    return (1 << usable) - 1


def _priority_flag() -> int:
    raw = (os.environ.get("KTS_GYROFLOW_PRIORITY") or "low").strip().lower()
    if raw in ("idle", "0"):
        return 0x00000040          # IDLE_PRIORITY_CLASS
    if raw in ("normal", "off"):
        return 0
    return 0x00004000              # BELOW_NORMAL_PRIORITY_CLASS


def _apply_affinity(pid: int, mask: int | None) -> None:
    if not mask:
        return
    kernel32 = ctypes.windll.kernel32
    handle = kernel32.OpenProcess(0x0200, False, pid)   # PROCESS_SET_INFORMATION
    if not handle:
        return
    try:
        kernel32.SetProcessAffinityMask(handle, mask)
    finally:
        kernel32.CloseHandle(handle)


def _export(gyroflow: Path, video: Path, out_json: Path) -> dict[str, Any]:
    # Gyroflow resolves paths against ITS working directory, not ours:
    # always hand it absolute paths.
    video = video.resolve()
    out_json = out_json.resolve()
    out_json.parent.mkdir(parents=True, exist_ok=True)
    if out_json.exists():
        out_json.unlink()
    cmd = [
        str(gyroflow),
        str(video),
        "--export-metadata",
        f"2:{out_json}",
    ]
    timeout = _timeout_sec()
    proc = subprocess.Popen(
        cmd,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=_priority_flag(),
    )
    _apply_affinity(proc.pid, _affinity_mask())
    try:
        stdout, _ = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        proc.kill()
        with suppress(Exception):
            proc.communicate(timeout=10)
        raise RuntimeError(
            f"Gyroflow export timed out after {timeout} s for {video.name} "
            f"(child killed; CPU was throttled to keep the UI responsive)")
    if not out_json.is_file():
        raise RuntimeError(
            f"Gyroflow produced no metadata export for {video.name} "
            f"(rc={proc.returncode}):\n{(stdout or '')[-1500:]}"
        )
    return json.loads(out_json.read_text(encoding="utf-8"))


def _facts(parsed: dict[str, Any]) -> dict[str, Any]:
    cam = parsed.get("camera_identifier") or {}
    return {
        "imu_samples": len(parsed.get("raw_imu") or []),
        "detected_source": parsed.get("detected_source") or "",
        "camera_identifier": cam.get("identifier") or "",
        "lens_model": cam.get("lens_model") or "",
        "frame_rate": parsed.get("frame_rate"),
        "frame_readout_time": parsed.get("frame_readout_time"),
        "has_lens_profile": parsed.get("lens_profile") is not None,
        "has_lens_positions": bool(parsed.get("lens_positions")),
    }


def check(
    original: Path,
    final: Path,
    gyroflow: Path,
    scratch: Path,
) -> dict[str, Any]:
    """Compare what Gyroflow parses from original vs final.

    PASS requires: non-zero IMU samples in the final, and every
    consumer-visible fact equal to the original.
    """
    size = max(original.stat().st_size, final.stat().st_size)
    limit = _max_bytes()
    if not _force_full() and limit > 0 and size > limit:
        return {
            "tool": str(gyroflow),
            "status": SKIPPED,
            "detail": (
                "large file: Gyroflow headless export needs several GiB of "
                f"RAM ({size / 1024 ** 3:.1f} GiB file > "
                f"{limit / 1024 ** 3:.1f} GiB limit); full-file structural/"
                "payload checks still ran. Set KTS_GYROFLOW_FULL=1 to force."
            ),
            "original": {},
            "final": {},
            "mismatches": {},
            "skipped_reason": "memory_guard",
        }

    # Sequential export: parse one file at a time and drop the JSON/dict before
    # starting the second one, so peak memory is one parse instead of two.
    src_parsed = _export(gyroflow, original, scratch / "gyro_original.json")
    src = _facts(src_parsed)
    del src_parsed
    out_parsed = _export(gyroflow, final, scratch / "gyro_final.json")
    out = _facts(out_parsed)
    del out_parsed

    mismatches = {
        k: {"original": src[k], "final": out[k]}
        for k in src
        if k != "imu_samples" and src[k] != out[k]
    }

    status = PASS
    detail = ""
    if out["imu_samples"] == 0:
        status = FAIL
        detail = "Gyroflow read zero IMU samples from the final output"
    elif out["imu_samples"] != src["imu_samples"]:
        status = FAIL
        detail = (
            f"IMU sample count differs: original {src['imu_samples']} vs "
            f"final {out['imu_samples']}"
        )
    elif mismatches:
        status = FAIL
        detail = f"consumer-visible metadata differs: {mismatches}"
    else:
        detail = (
            f"{out['imu_samples']} IMU samples, "
            f"{out['detected_source']}, identifier and timeline match"
        )

    return {
        "tool": str(gyroflow),
        "status": status,
        "detail": detail,
        "original": src,
        "final": out,
        "mismatches": mismatches,
    }
