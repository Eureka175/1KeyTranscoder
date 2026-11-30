#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v0.9.24 follow-up regression suite.

Fast, deterministic coverage for the v0.9.24 changes that are *not* already
pinned by the existing suites:

1. **Two English help views** — ``--help`` (common options + examples) and
   ``--help-all`` (complete reference).  The full view must contain every long
   option the parser actually registers; both must be pure English (no CJK).
   The expected option set is derived from ``production/cli.py`` instead of a
   frozen list, so a new option cannot silently disappear from the reference
   (and ``-h/--help``, registered as two option strings in one
   ``add_argument`` call, is added by hand because the source-scan only sees a
   leading ``--`` token).
2. **Dashboard status + render** — ``DashboardStatus`` JSON row fields
   (frames/total/fps) and the auto-scroll window of ``dashboard_ui.render``:
   the currently encoding file must stay visible and queued rows must appear.
3. **Cancellation primitives** — ``core.cancel.request_stop`` kills a
   registered child process, and ``CancelableThreadPoolExecutor`` propagates
   ``KeyboardInterrupt`` immediately instead of joining in-flight workers.
4. **rigaya decode policy** — Sony is preventive software decode while its
   metadata tracks are kept, hardware with ``--no-metadata``, non-Sony
   hardware, policy ``off`` software.
5. **FFmpeg hardware format conversion** — when the encoder target differs
   from the source format, the candidate chain must do the conversion
   device-side (``scale_cuda``) instead of handing a source-format frame to
   CPU swscale (the "no pure-CPU download" contract), plus the deterministic
   software fallbacks (no caps, ``KTS_FFMPEG_HWDECODE=off``).
6. **Creation-time normalization** — ``preservation.creation_times`` copies
   mvhd/tkhd/mdhd times from source to output, and a second call is
   idempotent.  The two inputs are tiny 0.2 s lavfi clips with explicit
   different ``creation_time`` metadata, so the test never depends on wall
   clock differences.
7. **Gyroflow resource guards** — size guard short-circuits before spawning a
   (possibly missing) Gyroflow, and the timeout / affinity / priority env
   hooks have stable defaults.

Every temp file lives under one ``tempfile.mkdtemp()`` tree that is removed at
the end; no child process is left behind.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Callable, Iterator

from ..paths import FFMPEG, ROOT, record, section

CLI = ROOT / "1kt.py"

#: CJK unified ideographs: the help text is English-only, and a stray Chinese
#: fragment in it is exactly what the "two English views" change removed.
_CJK_RE = re.compile(r"[\u4e00-\u9fff]")

#: substring of the dashboard auto-scroll marker line.  Matched as a substring
#: because the full line also holds the window range ("文件窗口 A-B / N").
_AUTOSCROLL_MARK = "\u81ea\u52a8\u8ddf\u968f\u5f53\u524d\u8fdb\u884c\u4e2d\u6587\u4ef6"

#: tiny clip used by the creation-time test (kept at 0.2 s: the shared machine
#: may be running a full-file remux concurrently).
_CLIP_FILTER = [
    "-hide_banner", "-v", "error", "-y",
    "-f", "lavfi",
    "-i", "color=c=black:s=320x240:r=30:d=0.2",
    "-c:v", "libx264", "-pix_fmt", "yuv420p",
]


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------


@contextlib.contextmanager
def _temp_env(**updates: str | None) -> Iterator[None]:
    """Temporarily set/delete environment variables (None = delete)."""
    saved: dict[str, str | None] = {}
    try:
        for key, value in updates.items():
            saved[key] = os.environ.get(key)
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        yield
    finally:
        for key, value in saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


def _run_cli(*args: str, timeout: int = 180) -> subprocess.CompletedProcess:
    """Run the real CLI entry point with this interpreter."""
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    return subprocess.run(
        [sys.executable, str(CLI), *args],
        cwd=str(ROOT),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        env=env,
    )


def _guard(title: str, fn: Callable[[], None]) -> None:
    """Run one section; an exception becomes one FAIL instead of losing the rest."""
    section(title)
    try:
        fn()
    except Exception as exc:                       # noqa: BLE001
        record(f"{title} (exception)", False,
               f"{type(exc).__name__}: {exc}")


# ---------------------------------------------------------------------------
# 1. CLI help: two English views
# ---------------------------------------------------------------------------


def _expected_long_options() -> set[str]:
    """Every long option registered in ``production/cli.py``, plus ``--help``.

    ``-h/--help`` is one ``add_argument("-h", "--help", ...)`` call, so the
    regex (which requires the first quoted token to start with ``--``) cannot
    see it; it is added explicitly.  ``--help-all`` *is* seen because it is the
    first option string of its own call, so it needs no manual entry -- but it
    is harmless to state the property in the assertion detail.
    """
    source = (ROOT / "production" / "cli.py").read_text(encoding="utf-8")
    return set(re.findall(r'add_argument\(\s*["\'](--[a-z0-9-]+)', source)) | {
        "--help",
    }


def _test_cli_help() -> None:
    if not CLI.is_file():
        record("v0924.help 1kt.py 存在", False, f"missing {CLI}")
        return

    # ---- short view: common options + examples, all English ---------------
    short = _run_cli("--help")
    short_text = short.stdout or ""
    record("v0924.help --help 退出码 0", short.returncode == 0,
           f"rc={short.returncode} len={len(short_text)}")
    common_tokens = [
        "--help-all", "--input", "--output", "--preset", "--encoder",
        "--check", "--jobs", "--channel-sync", "--remux", "--no-metadata",
        "--dji-join",
    ]
    missing_common = [tok for tok in common_tokens if tok not in short_text]
    record("v0924.help --help 含全部常用选项", not missing_common,
           f"missing={missing_common}")
    record("v0924.help --help 含示例 (Examples / 可复制命令行)",
           "Examples" in short_text
           and "python 1kt.py --input IN --output OUT" in short_text,
           f"examples={'Examples' in short_text}")
    short_cjk = _CJK_RE.findall(short_text)
    record("v0924.help --help 全英文 (无 CJK)", not short_cjk,
           f"cjk={''.join(short_cjk[:12])!r}")

    # ---- full view: every parser long option, examples, all English -------
    full = _run_cli("--help-all")
    full_text = full.stdout or ""
    record("v0924.help --help-all 退出码 0", full.returncode == 0,
           f"rc={full.returncode} len={len(full_text)}")
    expected = _expected_long_options()
    missing_full = sorted(opt for opt in expected if opt not in full_text)
    record("v0924.help --help-all 含 parser 注册的每一个长选项",
           not missing_full,
           f"expected={len(expected)} missing={missing_full}")
    record("v0924.help --help-all 含示例与分组参考",
           "Examples" in full_text and "usage:" in full_text,
           f"examples={'Examples' in full_text} "
           f"usage={'usage:' in full_text}")
    full_cjk = _CJK_RE.findall(full_text)
    record("v0924.help --help-all 全英文 (无 CJK)", not full_cjk,
           f"cjk={''.join(full_cjk[:12])!r}")
    record("v0924.help 两个视图是两个不同的输出", short_text != full_text
           and len(full_text) > len(short_text),
           f"short={len(short_text)} full={len(full_text)}")


# ---------------------------------------------------------------------------
# 2. Dashboard status + render
# ---------------------------------------------------------------------------


def _row(name: str, status: str, *, backend: str = "nvenc",
         frames: int = 0, total_frames: int = 0, fps: float = 0.0,
         elapsed: float | None = None, detail: str = "") -> dict[str, Any]:
    return {
        "name": name, "backend": backend, "status": status,
        "detail": detail, "frames": frames,
        "total_frames": total_frames, "fps": fps, "elapsed": elapsed,
    }


def _test_dashboard(tmp: Path) -> None:
    from core import dashboard_ui
    from core.dashboard import DashboardStatus

    json_path = tmp / "dash" / "dashboard.json"
    status = DashboardStatus(json_path)
    source = tmp / "in" / "clip.MP4"
    status.admit(source, "hq", "nvenc")
    status.start(source, "hq", "nvenc")
    status.update(source, "encoding", frames=12345, total_frames=23456,
                  fps=45.6)
    status.mark_finished()

    record("v0924.dashboard 状态 JSON 已写出", json_path.is_file(),
           f"{json_path}")
    data = json.loads(json_path.read_text(encoding="utf-8")) \
        if json_path.is_file() else {}
    rows = data.get("rows") or []
    row = rows[0] if rows else {}
    record("v0924.dashboard JSON 行字段 frames/total_frames/fps 落盘",
           row.get("frames") == 12345
           and row.get("total_frames") == 23456
           and row.get("fps") == 45.6,
           f"frames={row.get('frames')} total={row.get('total_frames')} "
           f"fps={row.get('fps')}")
    record("v0924.dashboard finished 标记落盘", data.get("finished") is True,
           f"finished={data.get('finished')}")

    # ---- render: 22 done + 2 encoding + 6 queued --------------------------
    synthetic: list[dict[str, Any]] = []
    for i in range(22):
        synthetic.append(_row(f"clip_done_{i:02d}.MP4", "done",
                              frames=100, total_frames=100, fps=30.0,
                              elapsed=12.0))
    synthetic.append(_row("clip_enc_01.MP4", "encoding",
                          frames=12345, total_frames=23456, fps=45.6,
                          elapsed=100.0))
    synthetic.append(_row("clip_enc_02.MP4", "encoding",
                          detail="probing", elapsed=1.0))
    for i in range(6):
        synthetic.append(_row(f"clip_queued_{i:02d}.MP4", "queued"))
    payload = {
        "meta": {"encoders": "nvenc", "preset": "hq", "check": "basic",
                 "gpu": "RTX 4090", "total": len(synthetic)},
        "finished": False,
        "timestamp": "12:00:00",
        "rows": synthetic,
    }
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        dashboard_ui.render(payload)
    painted = buffer.getvalue()

    record("v0924.dashboard 看板窗口含进行中文件行",
           "clip_enc_01.MP4" in painted and "clip_enc_02.MP4" in painted,
           f"enc01={'clip_enc_01.MP4' in painted} "
           f"enc02={'clip_enc_02.MP4' in painted}")
    record("v0924.dashboard 看板显示帧进度 (12,345 / 23,456 frames)",
           "12,345 / 23,456 frames" in painted,
           f"progress={'12,345 / 23,456 frames' in painted}")
    record("v0924.dashboard 看板显示速度 (45.6 fps)",
           "45.6 fps" in painted, f"fps={'45.6 fps' in painted}")
    record("v0924.dashboard 看板自动跟随进行中文件 (滚动标记)",
           _AUTOSCROLL_MARK in painted,
           f"marker={_AUTOSCROLL_MARK in painted}")
    record("v0924.dashboard 看板窗口到达队尾 (queued 行可见)",
           "clip_queued_05.MP4" in painted,
           f"tail={'clip_queued_05.MP4' in painted}")


# ---------------------------------------------------------------------------
# 3. Cancellation primitives
# ---------------------------------------------------------------------------


def _test_cancellation() -> None:
    from core import cancel
    from core.cancel import CancelableThreadPoolExecutor

    # ---- request_stop kills a registered child process --------------------
    proc: subprocess.Popen | None = None
    cancel.reset()
    try:
        proc = subprocess.Popen(
            [sys.executable, "-c", "import time; time.sleep(30)"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        cancel.register_process(proc)
        signalled = cancel.request_stop()
        exit_code = proc.wait(timeout=10)
        record("v0924.cancel request_stop 终止已注册子进程",
               exit_code is not None and proc.poll() is not None,
               f"rc={exit_code} signalled={signalled}")
        record("v0924.cancel request_stop 后 is_stopped() 为真",
               cancel.is_stopped() is True,
               f"stopped={cancel.is_stopped()}")
        record("v0924.cancel request_stop 返回被登记的进程数",
               signalled >= 1, f"signalled={signalled}")
    finally:
        if proc is not None and proc.poll() is None:
            proc.kill()
            proc.wait(timeout=10)
        cancel.reset()

    # ---- CancelableThreadPoolExecutor does not join on Ctrl+C ------------
    pool = CancelableThreadPoolExecutor(max_workers=1)
    started = time.monotonic()
    propagated = False
    try:
        with pool:
            pool.submit(time.sleep, 0.2)
            raise KeyboardInterrupt
    except KeyboardInterrupt:
        propagated = True
    elapsed = time.monotonic() - started
    record("v0924.cancel 线程池: Ctrl+C 立即传播 (不等待 worker)",
           propagated and elapsed < 2.0,
           f"propagated={propagated} elapsed={elapsed:.3f}s")
    record("v0924.cancel 线程池: KeyboardInterrupt 路径已 shut down",
           getattr(pool, "_shutdown", True) is True,
           f"_shutdown={getattr(pool, '_shutdown', None)!r}")
    record("v0924.cancel 线程池: 中断设置全局停止标志",
           cancel.is_stopped() is True, f"stopped={cancel.is_stopped()}")
    cancel.reset()
    record("v0924.cancel reset() 清空停止标志",
           cancel.is_stopped() is False, f"stopped={cancel.is_stopped()}")


# ---------------------------------------------------------------------------
# 4. rigaya decode policy
# ---------------------------------------------------------------------------


def _test_decode_policy() -> None:
    from encoders import hwdecode

    # The A/B override hook would change the decision under test.
    with _temp_env(KTS_HWDECODE_POLICY=None):
        kwargs = dict(backend="nvenc", codec="hevc", chroma="4:2:2", depth=10)

        sony_kept = hwdecode.route_decode(
            policy=hwdecode.POLICY_AUTO, source_kind=hwdecode.SOURCE_SONY,
            metadata_kept=True, **kwargs)
        record("v0924.decode Sony + 保留元数据 -> 软件解码 (预防性, 非回退)",
               sony_kept.hardware is False
               and sony_kept.reader == hwdecode.READER_SW
               and sony_kept.reason == hwdecode.R_SONY_SOFTWARE,
               f"hw={sony_kept.hardware} reader={sony_kept.reader} "
               f"reason={sony_kept.reason} warnings={sony_kept.warnings}")
        record("v0924.decode Sony 软件决策不是失败/回退警告",
               sony_kept.warnings == [],
               f"warnings={sony_kept.warnings}")

        sony_dropped = hwdecode.route_decode(
            policy=hwdecode.POLICY_AUTO, source_kind=hwdecode.SOURCE_SONY,
            metadata_kept=False, **kwargs)
        record("v0924.decode Sony + --no-metadata -> 硬件解码 (元数据轨已丢)",
               sony_dropped.hardware is True
               and sony_dropped.reader == hwdecode.READER_HW
               and sony_dropped.reason == hwdecode.R_SONY_NO_METADATA,
               f"hw={sony_dropped.hardware} reader={sony_dropped.reader} "
               f"reason={sony_dropped.reason}")

        non_sony = hwdecode.route_decode(
            policy=hwdecode.POLICY_AUTO,
            source_kind=hwdecode.SOURCE_NON_SONY, **kwargs)
        record("v0924.decode 非 Sony -> 硬件解码",
               non_sony.hardware is True
               and non_sony.reader == hwdecode.READER_HW,
               f"hw={non_sony.hardware} reader={non_sony.reader} "
               f"reason={non_sony.reason}")

        off = hwdecode.route_decode(
            policy=hwdecode.POLICY_OFF,
            source_kind=hwdecode.SOURCE_NON_SONY, **kwargs)
        record("v0924.decode policy=off -> 软件解码",
               off.hardware is False
               and off.reader == hwdecode.READER_SW
               and off.reason == hwdecode.R_POLICY_OFF,
               f"hw={off.hardware} reader={off.reader} reason={off.reason}")


# ---------------------------------------------------------------------------
# 5. FFmpeg hardware format conversion planning
# ---------------------------------------------------------------------------


def _test_hw_conversion() -> None:
    from encoders.hwdecode_ffmpeg import (
        SUBSTRATE_SW, HwDecodeCaps, _transfer_candidates, plan_decode,
    )

    # Source p010le (4:2:0 10-bit surface) -> encoder wants yuv420p
    # (8-bit 4:2:0): conversion must happen device-side.
    candidates = _transfer_candidates(
        "cuda", surface="p010le", target="yuv420p10le",
        out_surface="nv12", out_target="yuv420p")
    record("v0924.hwconv 需要转换时给出候选路由", bool(candidates),
           f"candidates={[c.filters for c in candidates]}")
    first = candidates[0] if candidates else None
    chain = ",".join(first.filters) if first is not None else ""
    record("v0924.hwconv 首选 = 设备端 scale_cuda -> hwdownload -> "
           "CPU format",
           first is not None
           and first.direct is False
           and "scale_cuda=format=nv12" in chain
           and "hwdownload,format=nv12" in chain
           and "format=yuv420p" in chain,
           f"filters={first.filters if first is not None else None}")
    pure_download = [
        c.filters for c in candidates
        if len(c.filters) == 1
        and c.filters[0].startswith("hwdownload,format=")
    ]
    record("v0924.hwconv 无纯 CPU 下载候选 (转换不落到 swscale)",
           not pure_download, f"pure_download_candidates={pure_download}")

    # ---- deterministic software fallbacks ---------------------------------
    no_caps = plan_decode(caps=None, ffmpeg=None, codec="hevc",
                          chroma="4:2:2", depth=10)
    record("v0924.hwconv 无 caps -> 软件计划 (no_ffmpeg_caps)",
           no_caps.substrate == SUBSTRATE_SW
           and no_caps.reason == "no_ffmpeg_caps"
           and no_caps.hardware is False,
           f"substrate={no_caps.substrate} reason={no_caps.reason}")
    with _temp_env(KTS_FFMPEG_HWDECODE="off"):
        forced = plan_decode(caps=HwDecodeCaps(), ffmpeg=FFMPEG,
                             codec="hevc", chroma="4:2:2", depth=10)
        record("v0924.hwconv KTS_FFMPEG_HWDECODE=off -> 软件计划 (forced_off)",
               forced.substrate == SUBSTRATE_SW
               and forced.reason == "forced_off"
               and forced.hardware is False,
               f"substrate={forced.substrate} reason={forced.reason}")


# ---------------------------------------------------------------------------
# 6. Creation-time normalization
# ---------------------------------------------------------------------------


def _moov_times(path: Path) -> dict[str, Any]:
    """mvhd + per-track tkhd/mdhd times, read with the module's own helpers."""
    from preservation import creation_times

    _offset, blob = creation_times._read_moov(path)
    parsed = creation_times._parse(blob, 8)
    mvhd = parsed.get("mvhd") or {}
    return {
        "mvhd": (mvhd.get("creation"), mvhd.get("modification")),
        "tracks": [
            (
                track.get("id"),
                (track.get("tkhd") or {}).get("creation"),
                (track.get("tkhd") or {}).get("modification"),
                (track.get("mdhd") or {}).get("creation"),
                (track.get("mdhd") or {}).get("modification"),
            )
            for track in parsed.get("tracks", [])
        ],
    }


def _test_creation_times(tmp: Path) -> None:
    from preservation import creation_times

    if not FFMPEG.is_file():
        record("v0924.ct 素材生成 (bundled ffmpeg 可用)", False,
               f"missing {FFMPEG}")
        return
    clip_dir = tmp / "creation_times"
    clip_dir.mkdir(parents=True, exist_ok=True)
    source = clip_dir / "src.mp4"
    output = clip_dir / "out.mp4"

    def _make(path: Path, creation_time: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [str(FFMPEG), *_CLIP_FILTER,
             "-metadata", f"creation_time={creation_time}", str(path)],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True, encoding="utf-8",
            errors="replace", timeout=120,
        )

    made_source = _make(source, "2021-06-01T00:00:00")
    made_output = _make(output, "2022-09-01T00:00:00")
    record("v0924.ct 生成两个仅 creation_time 不同的 0.2s 素材",
           made_source.returncode == 0 and made_output.returncode == 0
           and source.is_file() and output.is_file(),
           f"rc={made_source.returncode}/{made_output.returncode}")
    if not (source.is_file() and output.is_file()):
        return

    before_source = _moov_times(source)
    before_output = _moov_times(output)
    record("v0924.ct 前置条件: 两素材 moov 时间不同",
           before_source != before_output,
           f"src={before_source} out={before_output}")

    patched = creation_times.normalize_creation_times(
        source, output, log=lambda *_args: None)
    record("v0924.ct 首次调用返回被补丁的时间字段数 (mvhd+tkhd+mdhd)",
           patched == 6,
           f"patched={patched}")

    after_source = _moov_times(source)
    after_output = _moov_times(output)
    record("v0924.ct mvhd creation/modification 已复制源文件",
           after_output["mvhd"] == after_source["mvhd"],
           f"src={after_source['mvhd']} out={after_output['mvhd']}")

    track_ids = [t[0] for t in after_source["tracks"]]
    record("v0924.ct 逐轨 tkhd/mdhd 时间已复制源文件",
           after_output["tracks"] == after_source["tracks"]
           and track_ids == [1],
           f"src_tracks={after_source['tracks']} "
           f"out_tracks={after_output['tracks']}")

    patched_again = creation_times.normalize_creation_times(
        source, output, log=lambda *_args: None)
    record("v0924.ct 第二次调用幂等 (字段数相同, 文件不再变化)",
           patched_again == patched and _moov_times(output) == after_output,
           f"patched_again={patched_again} stable="
           f"{_moov_times(output) == after_output}")


# ---------------------------------------------------------------------------
# 7. Gyroflow resource guards
# ---------------------------------------------------------------------------


def _test_gyroflow_guards(tmp: Path) -> None:
    from preservation import gyroflow

    probe = Path(__file__).resolve()          # exists; size > 1 byte
    scratch = tmp / "gyro_scratch"
    scratch.mkdir(parents=True, exist_ok=True)

    with _temp_env(KTS_GYROFLOW_MAX_BYTES=None):
        record("v0924.gyro _max_bytes 默认 0 (关闭大小门)",
               gyroflow._max_bytes() == 0,
               f"max_bytes={gyroflow._max_bytes()}")

    # Any real file is larger than 1 byte; the size guard must answer before
    # spawning the (intentionally missing) Gyroflow executable.
    with _temp_env(KTS_GYROFLOW_MAX_BYTES="1", KTS_GYROFLOW_FULL=None):
        started = time.monotonic()
        skipped = gyroflow.check(
            probe, probe, Path("nonexistent-gyroflow.exe"), scratch)
        elapsed = time.monotonic() - started
        record("v0924.gyro 超过 KTS_GYROFLOW_MAX_BYTES -> SKIPPED/memory_guard",
               skipped.get("status") == gyroflow.SKIPPED
               and skipped.get("skipped_reason") == "memory_guard",
               f"status={skipped.get('status')} "
               f"reason={skipped.get('skipped_reason')}")
        record("v0924.gyro 大小门命中时不执行缺失的 Gyroflow (快速返回)",
               elapsed < 5.0
               and not (scratch / "gyro_original.json").exists(),
               f"elapsed={elapsed:.3f}s exports="
               f"{[p.name for p in scratch.iterdir()]}")

    with _temp_env(KTS_GYROFLOW_TIMEOUT=None):
        record("v0924.gyro _timeout_sec 默认 3600",
               gyroflow._timeout_sec() == 3600,
               f"timeout={gyroflow._timeout_sec()}")
    with _temp_env(KTS_GYROFLOW_TIMEOUT="123"):
        record("v0924.gyro KTS_GYROFLOW_TIMEOUT=123 -> 123",
               gyroflow._timeout_sec() == 123,
               f"timeout={gyroflow._timeout_sec()}")
    with _temp_env(KTS_GYROFLOW_TIMEOUT="not-a-number"):
        record("v0924.gyro 非法 KTS_GYROFLOW_TIMEOUT -> 默认 3600",
               gyroflow._timeout_sec() == 3600,
               f"timeout={gyroflow._timeout_sec()}")

    with _temp_env(KTS_GYROFLOW_AFFINITY=None):
        mask = gyroflow._affinity_mask()
        record("v0924.gyro _affinity_mask 默认 None 或正整数",
               mask is None or (isinstance(mask, int) and mask > 0),
               f"mask={mask}")

    with _temp_env(KTS_GYROFLOW_PRIORITY=None):
        record("v0924.gyro _priority_flag 默认 BELOW_NORMAL (0x4000)",
               gyroflow._priority_flag() == 0x4000,
               f"flag={gyroflow._priority_flag():#x}")
    with _temp_env(KTS_GYROFLOW_PRIORITY="normal"):
        record("v0924.gyro KTS_GYROFLOW_PRIORITY=normal -> 0",
               gyroflow._priority_flag() == 0,
               f"flag={gyroflow._priority_flag():#x}")


# ---------------------------------------------------------------------------
# suite entry point
# ---------------------------------------------------------------------------


def v0924_followups() -> None:
    """Fast v0.9.24 follow-up regression (help/dashboard/cancel/decode/...)."""
    section("v0.9.24 follow-up regression")
    tmp = Path(tempfile.mkdtemp(prefix="1kt-v0924-"))
    try:
        _guard("v0.9.24 CLI help (two English views)", _test_cli_help)
        _guard("v0.9.24 dashboard status + render",
               lambda: _test_dashboard(tmp))
        _guard("v0.9.24 cancellation primitives", _test_cancellation)
        _guard("v0.9.24 rigaya decode policy", _test_decode_policy)
        _guard("v0.9.24 hardware format-conversion planning",
               _test_hw_conversion)
        _guard("v0.9.24 creation-time normalization",
               lambda: _test_creation_times(tmp))
        _guard("v0.9.24 gyroflow resource guards",
               lambda: _test_gyroflow_guards(tmp))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        # Never leak the process-wide cancel flag into another suite.
        try:
            from core import cancel

            cancel.reset()
        except Exception:                          # noqa: BLE001
            pass
