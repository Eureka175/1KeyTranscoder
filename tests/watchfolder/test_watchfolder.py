#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Manual/system integration tests for ``scripts/watchfolder.py``.

Standard library only; runnable directly::

    python tests/watchfolder/test_watchfolder.py
    python tests/watchfolder/test_watchfolder.py --keep      # keep temp dirs
    python tests/watchfolder/test_watchfolder.py -k remux    # one case

The suite needs ``ffmpeg`` (an input clip is synthesised with lavfi) and a
working ``1kt.py``.  Cases that need ffmpeg are reported as SKIP when it is
not found.  Exit code 0 = every check passed.

Besides the end-to-end encode/remux/forwarding cases, the suite covers
settle-state recovery across config rewrites/restarts, stale staging and
stale lock recovery, the config-validation matrix (must exit 2 before 1kt
starts), a real collision-safe move (never overwrite `processed/`), and
remux failure mapping (failed source moved out, not retried on the next
pass).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).resolve().parents[2]
WATCHFOLDER = ROOT / "scripts" / "watchfolder.py"
FIXED_ENV = {**os.environ, "PYTHONIOENCODING": "utf-8"}

RESULTS: list[tuple[str, str, str]] = []   # (name, status, detail)
KEEP = False
CASE_FILTER = ""


# ---------------------------------------------------------------------------
# check helpers
# ---------------------------------------------------------------------------


def check(name: str, condition: bool, detail: str = "") -> bool:
    status = "PASS" if condition else "FAIL"
    RESULTS.append((name, status, detail))
    print(f"  [{status}] {name}" + (f" | {detail}" if detail else ""))
    return condition


def skip(name: str, reason: str) -> None:
    RESULTS.append((name, "SKIP", reason))
    print(f"  [SKIP] {name} | {reason}")


def fail_case(case: str, exc: BaseException) -> None:
    detail = f"{type(exc).__name__}: {exc}"
    RESULTS.append((f"{case}.setup", "FAIL", detail))
    print(f"  [FAIL] {case}.setup | {detail}")
    traceback.print_exc()


# ---------------------------------------------------------------------------
# process / fixture helpers
# ---------------------------------------------------------------------------


def find_ffmpeg() -> Path | None:
    for candidate in (ROOT / "tools" / "ffmpeg.exe",
                      ROOT / "tools" / "ffmpeg"):
        if candidate.is_file():
            return candidate
    found = shutil.which("ffmpeg")
    return Path(found) if found else None


def run_watchfolder(
    args: list[str], *, timeout: float = 900.0
) -> subprocess.CompletedProcess[str]:
    cmd = [sys.executable, str(WATCHFOLDER), *args]
    return subprocess.run(
        cmd,
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=FIXED_ENV,
        timeout=timeout,
    )


def output_of(result: subprocess.CompletedProcess[str]) -> str:
    return (result.stdout or "") + (result.stderr or "")


def make_clip(ffmpeg: Path, target: Path, *, seconds: int = 1) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        str(ffmpeg), "-y", "-v", "error",
        "-f", "lavfi",
        "-i", f"testsrc2=size=320x240:rate=10:duration={seconds}",
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "28",
        "-pix_fmt", "yuv420p", str(target),
    ]
    completed = subprocess.run(
        cmd, capture_output=True, text=True, encoding="utf-8",
        errors="replace", timeout=180,
    )
    if completed.returncode != 0:
        raise RuntimeError(
            f"ffmpeg failed ({completed.returncode}): "
            f"{(completed.stderr or '')[-500:]}"
        )


def ensure_base_clip(ffmpeg: Path, target: Path) -> Path:
    """Generate the shared tiny source clip once per test run."""
    if not target.is_file():
        make_clip(ffmpeg, target)
    return target


def write_config(path: Path, values: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(values, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return path


def base_config(input_dir: Path, output_dir: Path, **overrides: object) -> dict:
    config = {
        "input": str(input_dir),
        "output": str(output_dir),
        "mode": "encode",
        "encoder": "x265",
        "preset": "fast",
        "interval_seconds": 1,
        "settle_seconds": 0,
        "extra_args": ["--check", "basic"],
        "single_instance": True,
    }
    config.update(overrides)
    return config


def read_state(path: Path) -> dict:
    if not path.is_file():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def lock_path_for(config_path: Path, output_dir: Path) -> Path:
    digest = hashlib.sha1(
        str(config_path.resolve()).lower().encode("utf-8")
    ).hexdigest()[:12]
    return output_dir / f".watchfolder_{digest}.lock"


def _watchfolder_module():
    """Import scripts/watchfolder.py as a module (helpers/impl, no subprocess)."""
    sys.path.insert(0, str(ROOT))
    from scripts import watchfolder
    return watchfolder


def wait_for(predicate: Callable[[], bool], timeout: float = 15.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.1)
    return False


# ---------------------------------------------------------------------------
# cases
# ---------------------------------------------------------------------------


def case_help_smoke(root: Path) -> None:
    result = run_watchfolder(["--help"], timeout=120)
    text = output_of(result)
    check("help.exit_0", result.returncode == 0, f"rc={result.returncode}")
    check("help.mentions_config", "--config" in text, "")
    check("help.mentions_both_modes",
          "encode" in text and "remux" in text, "")


def case_config_errors(root: Path) -> None:
    missing = root / "does_not_exist.json"
    result = run_watchfolder(["--config", str(missing), "--once"], timeout=120)
    text = output_of(result)
    check("config.missing_rc2", result.returncode == 2,
          f"rc={result.returncode}")
    check("config.missing_message", "CONFIG ERROR" in text, "")

    bad = write_config(
        root / "bad_keys.json",
        {"input": str(root / "in_missing"), "output": str(root / "out"),
         "settle_second": 5},        # typo -> unknown key
    )
    result = run_watchfolder(["--config", str(bad), "--once"], timeout=120)
    text = output_of(result)
    check("config.unknown_key_rc2", result.returncode == 2,
          f"rc={result.returncode}")
    check("config.unknown_key_named", "settle_second" in text, "")


def case_unstable_not_processed(root: Path, ffmpeg: Path | None = None) -> None:
    base = root / "unstable"
    input_dir = base / "in"
    output_dir = base / "out"
    input_dir.mkdir(parents=True)
    output_dir.mkdir(parents=True)
    source = input_dir / "still_writing.mp4"
    source.write_bytes(b"\x00" * 4096)       # content irrelevant for the gate
    config = write_config(
        base / "cfg.json",
        base_config(input_dir, output_dir, settle_seconds=3600),
    )
    result = run_watchfolder(["--config", str(config), "--once"], timeout=120)
    text = output_of(result)
    check("unstable.rc0", result.returncode == 0, f"rc={result.returncode}")
    check("unstable.source_kept", source.is_file(), "")
    check("unstable.not_ready", "ready=0" in text, "")
    check("unstable.log_written", (base / "watchfolder.log").is_file(), "")
    state = read_state(base / ".watch_state.json")
    files = state.get("files", {}) if isinstance(state, dict) else {}
    check("unstable.state_tracks_file", "still_writing.mp4" in files,
          f"keys={sorted(files)}")
    if "still_writing.mp4" in files:
        entry = files["still_writing.mp4"]
        check("unstable.state_has_size_mtime",
              "size" in entry and "mtime_ns" in entry and
              "stable_since" in entry, "")
    staging = base / ".watch_staging"
    leftovers = list(staging.glob("pass_*")) if staging.is_dir() else []
    check("unstable.no_staging_left", not leftovers, "")


def case_dry_run_relative_paths(root: Path) -> None:
    base = root / "dryrun"
    input_dir = base / "in"
    output_dir = base / "out"
    input_dir.mkdir(parents=True)
    (input_dir / "dry.mp4").write_bytes(b"dry run payload")
    config = write_config(
        base / "configs" / "cfg.json",        # relative paths -> config dir
        {
            "input": "../in",
            "output": "../out",
            "settle_seconds": 0,
            "extra_args": ["--check", "basic"],
        },
    )
    result = run_watchfolder(
        ["--config", str(config), "--once", "--dry-run"], timeout=120
    )
    text = output_of(result)
    check("dryrun.rc0", result.returncode == 0, f"rc={result.returncode}")
    check("dryrun.source_kept", (input_dir / "dry.mp4").is_file(), "")
    check("dryrun.reports_plan", "[dry-run]" in text, "")
    check("dryrun.relative_input_resolved", str(input_dir.resolve()) in text,
          "")
    check("dryrun.no_1kt_work_dir",
          not (output_dir / ".1ktwork").exists(), "")
    staging = base / ".watch_staging"
    leftovers = list(staging.glob("pass_*")) if staging.is_dir() else []
    check("dryrun.no_staging_left", not leftovers, "")


def case_single_instance_lock(root: Path) -> None:
    base = root / "lock"
    input_dir = base / "in"
    output_dir = base / "out"
    input_dir.mkdir(parents=True)
    output_dir.mkdir(parents=True)
    config = write_config(
        base / "cfg.json",
        base_config(input_dir, output_dir, settle_seconds=3600),
    )
    lock_file = lock_path_for(config, output_dir)
    first = subprocess.Popen(
        [sys.executable, str(WATCHFOLDER), "--config", str(config),
         "--interval", "5"],
        cwd=str(ROOT),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=FIXED_ENV,
    )
    try:
        acquired = wait_for(lock_file.is_file, timeout=20)
        check("lock.lock_file_created", acquired, str(lock_file))
        time.sleep(1.0)          # let the first process finish locking
        second = run_watchfolder(["--config", str(config), "--once"],
                                 timeout=120)
        text = output_of(second)
        check("lock.second_instance_rc1", second.returncode == 1,
              f"rc={second.returncode}")
        check("lock.second_instance_message",
              "already running" in text, "")
    finally:
        if first.poll() is None:
            first.kill()
        try:
            first.wait(timeout=20)
        except subprocess.TimeoutExpired:            # pragma: no cover
            pass
    time.sleep(0.5)
    third = run_watchfolder(["--config", str(config), "--once"], timeout=120)
    check("lock.released_after_exit", third.returncode == 0,
          f"rc={third.returncode}")


def case_encode_and_failed_moves(root: Path, ffmpeg: Path) -> None:
    base = root / "encode"
    input_dir = base / "in"
    output_dir = base / "out"
    input_dir.mkdir(parents=True)
    output_dir.mkdir(parents=True)
    ensure_base_clip(ffmpeg, root / "fixtures" / "base.mp4")
    shutil.copy2(root / "fixtures" / "base.mp4", input_dir / "good.mp4")
    corrupt = input_dir / "corrupt.mp4"
    corrupt.write_bytes(b"this is not a video file\n" * 2000)
    config = write_config(
        base / "cfg.json", base_config(input_dir, output_dir)
    )
    started = time.monotonic()
    result = run_watchfolder(["--config", str(config), "--once"],
                             timeout=900)
    elapsed = time.monotonic() - started
    text = output_of(result)
    processed_dir = base / "processed"
    failed_dir = base / "failed"
    check("encode.rc0", result.returncode == 0, f"rc={result.returncode}")
    check("encode.input_empty_after_move",
          not any(input_dir.iterdir()), "")
    check("encode.good_moved_processed",
          (processed_dir / "good.mp4").is_file(), "")
    check("encode.corrupt_moved_failed",
          (failed_dir / "corrupt.mp4").is_file(), "")
    output_video = output_dir / "good.MP4"
    check("encode.output_created",
          output_video.is_file() and output_video.stat().st_size > 0,
          str(output_video))
    check("encode.no_output_for_corrupt",
          not (output_dir / "corrupt.MP4").exists(), "")
    failed_json = output_dir / "logs" / "failed_files.json"
    records = []
    if failed_json.is_file():
        try:
            records = json.loads(failed_json.read_text(encoding="utf-8"))
        except ValueError:
            records = []
    check("encode.failed_manifest_lists_corrupt",
          any("corrupt.mp4" in str(r.get("source"))
              for r in records if isinstance(r, dict)),
          f"records={len(records)}")
    log_text = ""
    log_path = base / "watchfolder.log"
    if log_path.is_file():
        log_text = log_path.read_text(encoding="utf-8", errors="replace")
    check("encode.log_moved_lines",
          "processed: good.mp4" in log_text and
          "failed   : corrupt.mp4" in log_text, "")
    check("encode.log_1kt_rc", "1kt finished rc=1" in log_text,
          "")
    state = read_state(base / ".watch_state.json")
    files = state.get("files", {}) if isinstance(state, dict) else {}
    check("encode.state_pruned_after_move",
          "good.mp4" not in files and "corrupt.mp4" not in files,
          f"keys={sorted(files)}")
    staging = base / ".watch_staging"
    leftovers = list(staging.glob("pass_*")) if staging.is_dir() else []
    check("encode.no_staging_left", not leftovers, "")
    check("encode.pass_summary_processed_1",
          "processed=1" in text and "failed=1" in text, "")
    print(f"  [INFO] encode pass took {elapsed:.1f}s "
          f"(1kt encode of one tiny clip + one corrupt probe failure)")


def case_remux_mode(root: Path, ffmpeg: Path) -> None:
    base = root / "remux"
    input_dir = base / "in"
    output_dir = base / "out"
    input_dir.mkdir(parents=True)
    output_dir.mkdir(parents=True)
    make_clip(ffmpeg, input_dir / "generic.mp4")
    config = write_config(
        base / "cfg.json",
        base_config(
            input_dir, output_dir, mode="remux",
            extra_args=["--check", "basic"],
        ),
    )
    started = time.monotonic()
    result = run_watchfolder(["--config", str(config), "--once"],
                             timeout=900)
    elapsed = time.monotonic() - started
    text = output_of(result)
    check("remux.rc0", result.returncode == 0, f"rc={result.returncode}")
    check("remux.source_moved_processed",
          (base / "processed" / "generic.mp4").is_file(), "")
    output = output_dir / "generic.mp4"
    check("remux.output_created",
          output.is_file() and output.stat().st_size > 0, str(output))
    summary = output_dir / "logs" / "remux_summary.json"
    status = None
    if summary.is_file():
        try:
            data = json.loads(summary.read_text(encoding="utf-8"))
            results = data.get("results") or []
            if results:
                status = results[0].get("status")
        except ValueError:
            status = None
    check("remux.summary_status_done", status == "done",
          f"status={status}")
    log_path = base / "watchfolder.log"
    log_text = (
        log_path.read_text(encoding="utf-8", errors="replace")
        if log_path.is_file() else ""
    )
    check("remux.mode_logged", "mode  : remux" in log_text, "")
    check("remux.no_staging_left",
          not list((base / ".watch_staging").glob("pass_*"))
          if (base / ".watch_staging").is_dir() else True, "")
    print(f"  [INFO] remux pass took {elapsed:.1f}s")


def case_collision_helper(root: Path) -> None:
    """Unit check for the never-overwrite destination logic."""
    sys.path.insert(0, str(ROOT))
    from scripts import watchfolder          # noqa: WPS433 (late import)

    destination_root = root / "collision" / "processed"
    destination_root.mkdir(parents=True)
    point = destination_root / "clip.MP4"
    point.write_bytes(b"old")
    first = watchfolder._unique_destination(point)
    check("collision.first_alternative",
          first != point and not first.exists(), str(first))
    check("collision.preserves_old", point.read_bytes() == b"old", "")
    first.write_bytes(b"new1")
    second = watchfolder._unique_destination(point)
    check("collision.second_alternative",
          second not in (point, first) and not second.exists(), str(second))
    check("collision.timestamp_before_suffix",
          second.name.startswith("clip_") and second.suffix == ".MP4",
          second.name)


def case_interrupt_cleanup(root: Path) -> None:
    """Ctrl+C semantics without a real console: cleanup + child shutdown."""
    sys.path.insert(0, str(ROOT))
    from scripts import watchfolder          # noqa: WPS433 (late import)

    base = root / "interrupt"
    input_dir = base / "in"
    output_dir = base / "out"
    input_dir.mkdir(parents=True)
    output_dir.mkdir(parents=True)
    source = input_dir / "pending.mp4"
    source.write_bytes(b"\x00" * 2048)
    config_path = write_config(
        base / "cfg.json", base_config(input_dir, output_dir)
    )
    config = watchfolder.load_config(str(config_path))
    logger = watchfolder.Logger(config.log_file)

    class _BoomRunner:
        """Stand-in for the 1kt child that gets interrupted immediately."""

        def run(self, _cmd: list[str]) -> int:      # noqa: ARG002
            raise KeyboardInterrupt

    try:
        state = watchfolder.StateStore(config.state_file, logger)
        state.load()
        raised = False
        try:
            watchfolder.run_pass(
                config, logger, state, _BoomRunner(),   # type: ignore[arg-type]
                dry_run=False, pass_no=1,
            )
        except KeyboardInterrupt:
            raised = True
        check("interrupt.propagates", raised, "")
        check("interrupt.source_left_in_input", source.is_file(), "")
        staging = base / ".watch_staging"
        leftovers = list(staging.glob("pass_*")) if staging.is_dir() else []
        check("interrupt.staging_cleaned", not leftovers, "")
        check("interrupt.state_saved",
              (base / ".watch_state.json").is_file(), "")
        log_text = (
            config.log_file.read_text(encoding="utf-8", errors="replace")
            if config.log_file.is_file() else ""
        )
        check("interrupt.staging_logged", "staged 1 file(s)" in log_text, "")

        # OneKtRunner._stop_child must reap a child that ignores Ctrl+C.
        old_grace = watchfolder.CHILD_GRACE_SECONDS
        watchfolder.CHILD_GRACE_SECONDS = 0.3
        dummy = None
        try:
            dummy = subprocess.Popen(
                [sys.executable, "-c", "import time; time.sleep(60)"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            runner = watchfolder.OneKtRunner(logger)
            runner._proc = dummy
            runner._stop_child()
            runner._proc = None
            check("interrupt.child_reaped",
                  dummy.poll() is not None,
                  f"poll={dummy.poll()}")
        finally:
            watchfolder.CHILD_GRACE_SECONDS = old_grace
            if dummy is not None and dummy.poll() is None:
                dummy.kill()
                dummy.wait(timeout=10)
    finally:
        logger.close()


def case_restart_state_recovery(root: Path) -> None:
    """The settle state must survive config rewrites / process restarts."""
    base = root / "restart"
    input_dir = base / "in"
    output_dir = base / "out"
    input_dir.mkdir(parents=True)
    output_dir.mkdir(parents=True)
    source = input_dir / "restart.mp4"
    source.write_bytes(b"\x00" * 4096)
    state_path = base / ".watch_state.json"       # output.parent default

    high = write_config(
        base / "cfg_high.json",
        base_config(input_dir, output_dir, settle_seconds=3600),
    )
    first = run_watchfolder(["--config", str(high), "--once", "--dry-run"],
                            timeout=120)
    text1 = output_of(first)
    check("restart.high_settle_rc0", first.returncode == 0,
          f"rc={first.returncode}")
    check("restart.high_settle_not_ready", "ready=0" in text1, "")
    check("restart.high_settle_source_kept", source.is_file(), "")
    state1 = read_state(state_path)
    files1 = state1.get("files", {}) if isinstance(state1, dict) else {}
    entry1 = files1.get("restart.mp4") if isinstance(files1, dict) else None
    check("restart.state_has_candidate", isinstance(entry1, dict), "")
    if not isinstance(entry1, dict):
        entry1 = {}
    stat = source.stat()
    check("restart.state_size_mtime",
          entry1.get("size") == stat.st_size
          and entry1.get("mtime_ns") == stat.st_mtime_ns,
          f"state={entry1}")
    stable_since = entry1.get("stable_since")

    # A new process with a rewritten config (same paths, settle 0) must see
    # the persisted stability clock and consider the file ready immediately.
    low = write_config(
        base / "cfg_low.json",
        base_config(input_dir, output_dir, settle_seconds=0),
    )
    second = run_watchfolder(["--config", str(low), "--once", "--dry-run"],
                             timeout=120)
    text2 = output_of(second)
    check("restart.low_settle_rc0", second.returncode == 0,
          f"rc={second.returncode}")
    check("restart.becomes_ready", "ready=1" in text2, "")
    check("restart.current_pass_planned",
          "[dry-run] would process restart.mp4" in text2, "")
    state2 = read_state(state_path)
    files2 = state2.get("files", {}) if isinstance(state2, dict) else {}
    entry2 = files2.get("restart.mp4") if isinstance(files2, dict) else {}
    check("restart.stable_since_preserved",
          isinstance(entry2, dict)
          and stable_since is not None
          and entry2.get("stable_since") == stable_since,
          f"{stable_since} -> {entry2.get('stable_since')}")


def case_stale_staging_cleanup(root: Path) -> None:
    """A pass_* dir left by a crashed instance is removed on the next start."""
    base = root / "stale_staging"
    input_dir = base / "in"
    output_dir = base / "out"
    input_dir.mkdir(parents=True)
    output_dir.mkdir(parents=True)
    (input_dir / "stale.mp4").write_bytes(b"\x00" * 1024)
    staging = base / ".watch_staging"             # output.parent default
    fake = staging / "pass_20000101_000000_999999" / "leftover.mp4"
    fake.parent.mkdir(parents=True)
    fake.write_bytes(b"leftover-from-crash")
    config = write_config(
        base / "cfg.json", base_config(input_dir, output_dir))
    result = run_watchfolder(["--config", str(config), "--once", "--dry-run"],
                             timeout=120)
    text = output_of(result)
    check("stale_staging.rc0", result.returncode == 0,
          f"rc={result.returncode}")
    check("stale_staging.stale_removed", not fake.exists(), str(fake))
    check("stale_staging.logged",
          "removed 1 stale staging dir(s)" in text, "")
    leftovers = list(staging.glob("pass_*")) if staging.is_dir() else []
    check("stale_staging.current_pass_cleaned", not leftovers,
          f"{[p.name for p in leftovers]}")
    check("stale_staging.plan_logged",
          "[dry-run] would process stale.mp4" in text, "")


def case_stale_lock_recovery(root: Path) -> None:
    """A lock *file* left by a dead process must not block the next start."""
    base = root / "stale_lock"
    input_dir = base / "in"
    output_dir = base / "out"
    input_dir.mkdir(parents=True)
    output_dir.mkdir(parents=True)
    config = write_config(
        base / "cfg.json",
        base_config(input_dir, output_dir, settle_seconds=3600),
    )
    wf = _watchfolder_module()
    cfg = wf.load_config(str(config))
    lock_path = wf.InstanceLock(cfg).path
    check("stale_lock.path_under_output",
          lock_path.parent == output_dir.resolve(), str(lock_path))
    lock_path.write_text("pid=999999\n", encoding="utf-8")  # stale, unlocked

    first = run_watchfolder(["--config", str(config), "--once"], timeout=120)
    text1 = output_of(first)
    check("stale_lock.rc0_proceeds", first.returncode == 0,
          f"rc={first.returncode}")
    check("stale_lock.acquires", "instance lock acquired" in text1, "")
    check("stale_lock.not_blocked", "already running" not in text1, "")
    check("stale_lock.file_still_there", lock_path.is_file(), "")

    # The advisory OS lock was released when the first process exited.
    second = run_watchfolder(["--config", str(config), "--once"], timeout=120)
    text2 = output_of(second)
    check("stale_lock.released_after_exit",
          second.returncode == 0 and "instance lock acquired" in text2,
          f"rc={second.returncode}")


def case_config_validation_matrix(root: Path) -> None:
    """Every invalid config must exit 2 with CONFIG ERROR and never start 1kt."""
    base = root / "config_matrix"
    input_dir = base / "in"
    output_dir = base / "out"
    input_dir.mkdir(parents=True)
    output_dir.mkdir(parents=True)
    good = base_config(input_dir, output_dir)
    # NB: the unknown-key contract is already covered by case_config_errors
    # (`config.unknown_key_rc2`); keep the matrix to the remaining categories.
    bad_cases: list[tuple[str, dict]] = [
        ("missing input key", {k: v for k, v in good.items()
                               if k != "input"}),
        ("missing output key", {k: v for k, v in good.items()
                                if k != "output"}),
        ("interval string", {**good, "interval_seconds": "60"}),
        ("settle negative", {**good, "settle_seconds": -5}),
        ("mode bad", {**good, "mode": "convert"}),
        ("encoder bad", {**good, "encoder": "h264"}),
        ("extra_args not list", {**good, "extra_args": "--check basic"}),
        ("extra_args structural --input",
         {**good, "extra_args": ["--input", "elsewhere"]}),
        ("extra_args duplicate --remux", {**good, "extra_args": ["--remux"]}),
        ("input dir missing", {**good, "input": str(base / "no_such_dir")}),
    ]
    for index, (name, data) in enumerate(bad_cases):
        config = write_config(base / f"bad_{index:02d}.json", data)
        result = run_watchfolder(
            ["--config", str(config), "--once", "--dry-run"], timeout=120)
        text = output_of(result)
        no_1kt = ("1kt finished rc" not in text
                  and "running: " not in text)
        check(f"config_matrix.{name.replace(' ', '_')}",
              result.returncode == 2 and "CONFIG ERROR" in text and no_1kt,
              f"rc={result.returncode}")


def case_remux_mixed_outcomes(root: Path, ffmpeg: Path) -> None:
    """One remux pass with both a success (collision) and a failure.

    One real 1kt remux invocation covers two requested cases efficiently:
    * a successful source must not overwrite an existing processed/ file
      (timestamp/counter suffix, old file untouched);
    * a corrupt source must be moved to failed/ without an output and must
      not be retried automatically on the next pass.
    """
    base = root / "remux_mixed"
    input_dir = base / "in"
    output_dir = base / "out"
    input_dir.mkdir(parents=True)
    output_dir.mkdir(parents=True)
    fixture = ensure_base_clip(ffmpeg, root / "fixtures" / "base.mp4")
    shutil.copy2(fixture, input_dir / "generic.mp4")
    corrupt = input_dir / "corrupt.mp4"
    corrupt.write_bytes(b"this is not a video file\n" * 2000)
    processed = base / "processed"                # input.parent default
    processed.mkdir(parents=True)
    existing = processed / "generic.mp4"
    existing.write_bytes(b"OLD-PROCESSED")
    config = write_config(
        base / "cfg.json",
        base_config(input_dir, output_dir, mode="remux"),
    )
    result = run_watchfolder(["--config", str(config), "--once"], timeout=900)
    text = output_of(result)

    # --- requested case: collision naming on a real move ---
    check("collision_move.rc0", result.returncode == 0,
          f"rc={result.returncode}")
    check("collision_move.source_moved", not any(input_dir.iterdir()), "")
    check("collision_move.old_preserved",
          existing.read_bytes() == b"OLD-PROCESSED", "")
    moved = sorted(processed.glob("generic_*.mp4"))
    check("collision_move.new_name_stamped", len(moved) == 1,
          f"{[p.name for p in moved]}")
    if moved:
        stamp = moved[0].name[len("generic_"):-len(".mp4")]
        check("collision_move.stamp_format",
              re.fullmatch(r"\d{8}_\d{6}", stamp) is not None, moved[0].name)
        check("collision_move.new_content_is_clip",
              moved[0].stat().st_size == fixture.stat().st_size
              and moved[0].stat().st_size > 0,
              f"{moved[0].stat().st_size}")
    check("collision_move.output_written",
          (output_dir / "generic.mp4").is_file(), "")
    log_path = base / "watchfolder.log"
    log_text = (log_path.read_text(encoding="utf-8", errors="replace")
                if log_path.is_file() else "")
    check("collision_move.logged_destination",
          "processed: generic.mp4" in log_text and "generic_" in log_text, "")

    check("remux_mixed.pass_summary",
          "processed=1" in text and "failed=1" in text, "")

    # --- requested case: remux failure mapping ---
    failed = base / "failed" / "corrupt.mp4"       # input.parent default
    check("remux_fail.rc0", result.returncode == 0,
          f"rc={result.returncode}")
    check("remux_fail.source_moved_failed", failed.is_file(), str(failed))
    check("remux_fail.no_output",
          not (output_dir / "corrupt.mp4").exists(), "")
    check("remux_fail.input_empty", not any(input_dir.iterdir()), "")
    summary_statuses: dict[str, str] = {}
    summary_path = output_dir / "logs" / "remux_summary.json"
    if summary_path.is_file():
        try:
            summary = json.loads(
                summary_path.read_text(encoding="utf-8"))
            for record in summary.get("results") or []:
                source = str(record.get("source", ""))
                summary_statuses[Path(source).name] = str(
                    record.get("status"))
        except ValueError:
            summary_statuses = {}
    check("remux_fail.summary_failed",
          summary_statuses.get("corrupt.mp4") == "failed",
          f"statuses={summary_statuses}")
    check("remux_fail.log_mentions_failure",
          "1kt finished rc=1" in log_text
          and "failed   : corrupt.mp4" in log_text
          and "remux" in log_text.lower(), "")

    # Failed files are moved out and not retried automatically: the next
    # pass has nothing ready and must not start 1kt again.
    before = failed.read_bytes()
    second = run_watchfolder(["--config", str(config), "--once"], timeout=300)
    text2 = output_of(second)
    check("remux_fail.no_retry_nothing_ready",
          "pass 1: nothing ready" in text2, "")
    check("remux_fail.no_retry_no_1kt", "1kt finished rc" not in text2, "")
    check("remux_fail.failed_preserved",
          failed.is_file() and failed.read_bytes() == before, "")
    check("remux_fail.no_input_recreated", not any(input_dir.iterdir()), "")


# ---------------------------------------------------------------------------
# runner
# ---------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    global KEEP, CASE_FILTER
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--keep", action="store_true",
                        help="keep the temporary test tree for inspection")
    parser.add_argument("-k", "--filter", default="",
                        help="only run cases whose name contains this text")
    args = parser.parse_args(argv)
    KEEP = bool(args.keep)
    CASE_FILTER = args.filter.lower()

    started = time.monotonic()
    print("=" * 70)
    print("watchfolder integration tests")
    print(f"repo  : {ROOT}")
    print(f"python: {sys.executable}")
    ffmpeg = find_ffmpeg()
    print(f"ffmpeg: {ffmpeg or 'NOT FOUND'}")
    print("=" * 70)

    temp_root = Path(tempfile.mkdtemp(prefix="1kt_watchfolder_test_"))
    print(f"temp  : {temp_root}")
    try:
        cases: list[tuple[str, Callable[[], None]]] = [
            ("help", lambda: case_help_smoke(temp_root)),
            ("config", lambda: case_config_errors(temp_root)),
            ("config_matrix",
             lambda: case_config_validation_matrix(temp_root)),
            ("unstable", lambda: case_unstable_not_processed(temp_root)),
            ("restart", lambda: case_restart_state_recovery(temp_root)),
            ("staging_cleanup",
             lambda: case_stale_staging_cleanup(temp_root)),
            ("stale_lock", lambda: case_stale_lock_recovery(temp_root)),
            ("dryrun", lambda: case_dry_run_relative_paths(temp_root)),
            ("lock", lambda: case_single_instance_lock(temp_root)),
            ("collision", lambda: case_collision_helper(temp_root)),
            ("interrupt", lambda: case_interrupt_cleanup(temp_root)),
        ]
        if ffmpeg is not None:
            cases.append(("remux_mixed", lambda: case_remux_mixed_outcomes(
                temp_root, ffmpeg)))
            cases.append(("encode", lambda: case_encode_and_failed_moves(
                temp_root, ffmpeg)))
            cases.append(("remux", lambda: case_remux_mode(
                temp_root, ffmpeg)))
        else:
            for missing in ("encode", "remux", "remux_mixed"):
                skip(missing, "ffmpeg not found")

        for name, function in cases:
            if CASE_FILTER and CASE_FILTER not in name:
                continue
            print(f"\n--- case: {name} ---")
            try:
                function()
            except Exception as exc:                    # noqa: BLE001
                fail_case(name, exc)
    finally:
        if KEEP:
            print(f"\n[kept] temp tree: {temp_root}")
        else:
            shutil.rmtree(temp_root, ignore_errors=True)

    elapsed = time.monotonic() - started
    passed = sum(1 for _, status, _ in RESULTS if status == "PASS")
    failed = sum(1 for _, status, _ in RESULTS if status == "FAIL")
    skipped = sum(1 for _, status, _ in RESULTS if status == "SKIP")
    print("\n" + "=" * 70)
    for name, status, detail in RESULTS:
        if status == "FAIL":
            print(f"  FAIL  {name}  {detail}")
    print(
        f"RESULT: {passed} passed, {failed} failed, {skipped} skipped "
        f"| elapsed {elapsed:.1f}s"
    )
    print("=" * 70)
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
