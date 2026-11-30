#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Unattended drop-folder driver for 1KeyTranscoder (watchfolder).

The reference documentation for this script is ``docs/watchfolder.md``.
Short version:

* one external JSON config file (``--config`` is the only required CLI
  option) -- see the schema in the docs;
* recursive scan of ``input`` for the project's video extensions;
* **stability gate**: a file is only ready once its ``(size, mtime_ns)``
  pair has been unchanged for ``settle_seconds``.  The per-file state is
  persisted in ``state_file`` so the clock is not reset on every restart;
* **per-pass staging**: ready files are hard-linked (fallback: copied) into
  a private staging root that preserves the relative layout; ``1kt.py`` is
  then run exactly once with ``--input <staging root>`` so it only ever
  sees this pass's files.  The source files are never moved at this point;
* **result mapping**: after 1kt finishes, the driver reads
  ``<output>/logs/failed_files.json`` (encode mode) or
  ``<output>/logs/remux_summary.json`` (remux mode) and verifies that an
  output artifact exists for every staged file.  Successful sources are
  moved to ``processed_dir`` and failed ones to ``failed_dir`` (relative
  layout preserved, existing files are never overwritten); files whose
  outcome cannot be proven are left in ``input`` for the next pass;
* failed files are **not** retried automatically (no ``--retry-list``);
* one instance per config file (advisory OS lock); Ctrl+C stops the 1kt
  child, removes staging and exits 0;
* console + append-only log file, standard library only.

Exit codes (driver level, not per-file):
    0   clean stop / completed pass.  Per-file failures are moved to
        ``failed_dir``; they are a normal pass outcome, not a driver error.
    1   another instance is already running for this config, or a pass
        could not be completed safely (1kt fatal, staging/move error,
        interrupted child).
    2   configuration error (missing/invalid config file, bad paths).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import signal
import subprocess
import sys
import threading
import time
import traceback
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.models import PRESETS                      # noqa: E402
from core.paths import VIDEO_EXTS, output_path_for   # noqa: E402

#: 1kt.py encoder choices; validated here so a typo fails fast at startup
#: instead of after the first file has been staged.
ENCODERS = ("x265", "svtav1", "nvenc", "qsv", "nvenc-av1", "qsv-av1")

#: 1kt.py options that would break this driver's staging contract if they
#: were passed through ``extra_args`` (the driver owns --input/--output and
#: the mode; --retry-list/--repair are out of scope for watchfolder).
STRUCTURAL_ARGS = frozenset(
    {"--input", "--output", "--remux", "--repair", "--retry-list",
     "--dji-join"}
)

CONFIG_KEYS = frozenset(
    {
        "input",
        "output",
        "encoder",
        "preset",
        "interval_seconds",
        "settle_seconds",
        "mode",
        "processed_dir",
        "failed_dir",
        "staging_dir",
        "state_file",
        "log_file",
        "extra_args",
        "headless",
        "single_instance",
    }
)

STATE_VERSION = 1
CHILD_POLL_SECONDS = 0.5
CHILD_GRACE_SECONDS = 5.0
CHILD_KILL_GRACE_SECONDS = 10.0


# ---------------------------------------------------------------------------
# logging
# ---------------------------------------------------------------------------


def _configure_stdio() -> None:
    """Never let a console write blow up the unattended loop.

    The 1kt child emits UTF-8 (we force ``PYTHONIOENCODING``), but the
    console might be a legacy code page; replace unencodable characters
    instead of raising ``UnicodeEncodeError``.
    """
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")        # type: ignore[attr-defined]
        except (AttributeError, ValueError, OSError):
            pass


def _console_write(text: str) -> None:
    try:
        print(text, flush=True)
    except UnicodeEncodeError:                          # pragma: no cover
        try:
            print(text.encode("ascii", "replace").decode("ascii"), flush=True)
        except Exception:                               # noqa: BLE001
            pass


class Logger:
    """Console + append-only log file with timestamps (stdlib only)."""

    def __init__(self, log_file: Path | None) -> None:
        self._lock = threading.RLock()
        self._fh = None
        if log_file is not None:
            try:
                log_file.parent.mkdir(parents=True, exist_ok=True)
                self._fh = log_file.open(
                    "a", encoding="utf-8", buffering=1, errors="replace"
                )
            except OSError as exc:
                _console_write(
                    f"[watchfolder] WARNING: cannot open log file "
                    f"{log_file}: {exc} (logging to console only)"
                )

    def _emit(self, level: str, message: str, *, console: bool = True) -> None:
        stamp = time.strftime("%Y-%m-%d %H:%M:%S")
        line = f"{stamp} | {level:<5} | {message}"
        with self._lock:
            if console:
                _console_write(line)
            if self._fh is not None:
                try:
                    self._fh.write(line + "\n")
                except OSError:
                    pass

    def info(self, message: str, *args: Any) -> None:
        self._emit("INFO", message % args if args else message)

    def warning(self, message: str, *args: Any) -> None:
        self._emit("WARN", message % args if args else message)

    def error(self, message: str, *args: Any) -> None:
        self._emit("ERROR", message % args if args else message)

    def child(self, line: str) -> None:
        """One line of 1kt output: raw on the console, tagged in the log."""
        _console_write(line)
        with self._lock:
            if self._fh is not None:
                stamp = time.strftime("%Y-%m-%d %H:%M:%S")
                try:
                    self._fh.write(f"{stamp} | 1KT   | {line}\n")
                except OSError:
                    pass

    def close(self) -> None:
        with self._lock:
            if self._fh is not None:
                try:
                    self._fh.close()
                except OSError:
                    pass
                self._fh = None


# ---------------------------------------------------------------------------
# configuration
# ---------------------------------------------------------------------------


class ConfigError(RuntimeError):
    """Unusable watchfolder configuration (driver exits with code 2)."""


@dataclass
class WatchConfig:
    config_path: Path
    input_dir: Path
    output_dir: Path
    encoder: str = "nvenc"
    preset: str = "hq"
    interval_seconds: float = 60.0
    settle_seconds: float = 10.0
    mode: str = "encode"
    processed_dir: Path | None = None
    failed_dir: Path | None = None
    staging_dir: Path | None = None
    state_file: Path | None = None
    log_file: Path | None = None
    extra_args: list[str] = field(default_factory=list)
    headless: bool = True
    single_instance: bool = True
    warnings: list[str] = field(default_factory=list, repr=False)


def _resolve_relative(base: Path, value: str) -> Path:
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = base / path
    return path.resolve()


def _require_str(raw: dict[str, Any], key: str) -> str:
    if key not in raw:
        raise ConfigError(f"missing required field '{key}'")
    value = raw[key]
    if not isinstance(value, str) or not value.strip():
        raise ConfigError(f"field '{key}' must be a non-empty string")
    return value.strip()


def _optional_str(raw: dict[str, Any], key: str) -> str | None:
    if key not in raw or raw[key] is None:
        return None
    value = raw[key]
    if not isinstance(value, str) or not value.strip():
        raise ConfigError(f"field '{key}' must be a non-empty string or null")
    return value.strip()


def _bool_field(raw: dict[str, Any], key: str, default: bool) -> bool:
    if key not in raw or raw[key] is None:
        return default
    value = raw[key]
    if not isinstance(value, bool):
        raise ConfigError(f"field '{key}' must be true or false")
    return value


def _number_field(
    raw: dict[str, Any], key: str, default: float, *, minimum: float
) -> float:
    if key not in raw or raw[key] is None:
        return default
    value = raw[key]
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ConfigError(f"field '{key}' must be a number")
    number = float(value)
    if number < minimum:
        raise ConfigError(f"field '{key}' must be >= {minimum:g}")
    return number


def _check_extra_args(raw: dict[str, Any], mode: str) -> list[str]:
    if "extra_args" not in raw or raw["extra_args"] is None:
        return []
    value = raw["extra_args"]
    if not isinstance(value, list) or any(
        not isinstance(item, str) for item in value
    ):
        raise ConfigError("field 'extra_args' must be a list of strings")
    extra = list(value)
    for item in extra:
        flag = item.split("=", 1)[0]
        if flag in STRUCTURAL_ARGS:
            raise ConfigError(
                f"extra_args must not contain '{flag}': the driver owns "
                f"--input/--output and selects the mode itself"
            )
        if mode == "remux" and flag in ("--encoder", "--preset"):
            raise ConfigError(
                f"extra_args must not contain '{flag}' in remux mode "
                f"(--remux does not take an encoder/preset)"
            )
    return extra


def load_config(config_arg: str) -> WatchConfig:
    """Load + validate the JSON config and resolve every relative path.

    Relative paths are resolved against the **directory containing the
    config file** (documented in docs/watchfolder.md).  The shipped sample
    lives in ``configs/`` and therefore uses ``..`` to reach the repo root.
    """
    config_path = Path(config_arg).expanduser()
    if not config_path.is_absolute():
        config_path = (Path.cwd() / config_path)
    config_path = config_path.resolve()
    if not config_path.is_file():
        raise ConfigError(f"config file not found: {config_path}")
    try:
        raw = json.loads(config_path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ConfigError(f"cannot read {config_path}: {exc}") from exc
    except ValueError as exc:
        raise ConfigError(f"invalid JSON in {config_path}: {exc}") from exc
    if not isinstance(raw, dict):
        raise ConfigError("config root must be a JSON object")

    unknown = sorted(
        key for key in raw
        if not str(key).startswith("_") and key not in CONFIG_KEYS
    )
    if unknown:
        raise ConfigError(
            "unknown config key(s): " + ", ".join(unknown)
            + " (keys starting with '_' are ignored as comments)"
        )

    base = config_path.parent
    input_dir = _resolve_relative(base, _require_str(raw, "input"))
    output_dir = _resolve_relative(base, _require_str(raw, "output"))
    if input_dir == output_dir:
        raise ConfigError("'input' and 'output' must be different directories")

    encoder = (_optional_str(raw, "encoder") or "nvenc").lower()
    if encoder not in ENCODERS:
        raise ConfigError(
            f"field 'encoder' must be one of: {', '.join(ENCODERS)}"
        )
    preset = (_optional_str(raw, "preset") or "hq").lower()
    if preset not in {p.lower() for p in PRESETS}:
        raise ConfigError(
            "field 'preset' must be one of: "
            + ", ".join(p.lower() for p in PRESETS)
        )

    mode = (_optional_str(raw, "mode") or "encode").lower()
    if mode not in ("encode", "remux"):
        raise ConfigError("field 'mode' must be 'encode' or 'remux'")
    extra_args = _check_extra_args(raw, mode)

    interval_seconds = _number_field(
        raw, "interval_seconds", 60.0, minimum=0.1
    )
    settle_seconds = _number_field(raw, "settle_seconds", 10.0, minimum=0.0)

    processed_raw = _optional_str(raw, "processed_dir")
    failed_raw = _optional_str(raw, "failed_dir")
    staging_raw = _optional_str(raw, "staging_dir")
    state_raw = _optional_str(raw, "state_file")
    log_raw = _optional_str(raw, "log_file")

    processed_dir = (
        _resolve_relative(base, processed_raw)
        if processed_raw is not None else input_dir.parent / "processed"
    )
    failed_dir = (
        _resolve_relative(base, failed_raw)
        if failed_raw is not None else input_dir.parent / "failed"
    )
    staging_dir = (
        _resolve_relative(base, staging_raw)
        if staging_raw is not None else output_dir.parent / ".watch_staging"
    )
    state_file = (
        _resolve_relative(base, state_raw)
        if state_raw is not None else output_dir.parent / ".watch_state.json"
    )
    log_file = (
        _resolve_relative(base, log_raw)
        if log_raw is not None else output_dir.parent / "watchfolder.log"
    )

    if processed_dir == failed_dir:
        raise ConfigError("'processed_dir' and 'failed_dir' must be different")
    if processed_dir in (input_dir, output_dir):
        raise ConfigError("'processed_dir' must not be the input/output dir")
    if failed_dir in (input_dir, output_dir):
        raise ConfigError("'failed_dir' must not be the input/output dir")
    if staging_dir in (input_dir, output_dir):
        raise ConfigError(
            "'staging_dir' must be a dedicated directory, not the "
            "input/output dir"
        )
    if output_dir.is_relative_to(input_dir):
        raise ConfigError(
            "'output' must not be inside 'input' (otherwise the driver would "
            "re-discover its own outputs)"
        )

    warnings: list[str] = []
    if staging_dir.is_relative_to(input_dir):
        warnings.append(
            f"'staging_dir' is inside 'input' ({staging_dir}); it is excluded "
            f"from scanning, but moving it outside 'input' is recommended"
        )
    if input_dir.is_relative_to(output_dir):
        warnings.append(
            f"'input' is inside 'output' ({input_dir}); 1kt.py will treat "
            f"output artifacts as part of its output tree -- verify this is "
            f"intended"
        )

    cfg = WatchConfig(
        config_path=config_path,
        input_dir=input_dir,
        output_dir=output_dir,
        encoder=encoder,
        preset=preset,
        interval_seconds=interval_seconds,
        settle_seconds=settle_seconds,
        mode=mode,
        processed_dir=processed_dir,
        failed_dir=failed_dir,
        staging_dir=staging_dir,
        state_file=state_file,
        log_file=log_file,
        extra_args=extra_args,
        headless=_bool_field(raw, "headless", True),
        single_instance=_bool_field(raw, "single_instance", True),
        warnings=warnings,
    )
    if not cfg.input_dir.is_dir():
        raise ConfigError(
            f"input directory does not exist: {cfg.input_dir} "
            f"(create it before starting watchfolder)"
        )
    return cfg


def log_config(cfg: WatchConfig, logger: Logger) -> None:
    logger.info("config: %s", cfg.config_path)
    logger.info("input : %s", cfg.input_dir)
    logger.info("output: %s", cfg.output_dir)
    if cfg.mode == "encode":
        logger.info(
            "mode  : encode | encoder=%s preset=%s",
            cfg.encoder, cfg.preset,
        )
    else:
        logger.info("mode  : remux (--remux --channel-sync)")
    logger.info(
        "timing: interval=%ss settle=%ss",
        f"{cfg.interval_seconds:g}", f"{cfg.settle_seconds:g}",
    )
    logger.info("processed: %s", cfg.processed_dir)
    logger.info("failed   : %s", cfg.failed_dir)
    logger.info("staging  : %s", cfg.staging_dir)
    logger.info("state    : %s", cfg.state_file)
    logger.info("log      : %s", cfg.log_file)
    logger.info(
        "options: headless=%s single_instance=%s extra_args=%s",
        cfg.headless, cfg.single_instance,
        json.dumps(cfg.extra_args, ensure_ascii=False),
    )


# ---------------------------------------------------------------------------
# single-instance lock (advisory, per config file)
# ---------------------------------------------------------------------------


class InstanceLock:
    """Advisory OS lock, one instance per config file.

    The lock file lives in the output directory (which is writable and is
    ours by definition) and is named after a hash of the absolute config
    path, so two *different* configs may run side by side while the same
    config cannot be started twice.  The OS releases the lock when the
    process dies, so a crashed instance never blocks the folder forever.
    """

    def __init__(self, cfg: WatchConfig) -> None:
        digest = hashlib.sha1(
            str(cfg.config_path).lower().encode("utf-8")
        ).hexdigest()[:12]
        self.path = cfg.output_dir / f".watchfolder_{digest}.lock"
        self._fh = None

    def acquire(self) -> bool:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            handle = self.path.open("a+", encoding="utf-8")
        except OSError:
            return False
        try:
            handle.seek(0, os.SEEK_END)
            if handle.tell() == 0:
                handle.write(f"pid={os.getpid()}\n")
                handle.flush()
            handle.seek(0)
            if sys.platform == "win32":
                import msvcrt

                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:                                       # pragma: no cover
                import fcntl

                fcntl.flock(
                    handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB
                )
        except OSError:
            handle.close()
            return False
        self._fh = handle
        return True

    def release(self) -> None:
        handle = self._fh
        self._fh = None
        if handle is None:
            return
        try:
            handle.seek(0)
            if sys.platform == "win32":
                import msvcrt

                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:                                       # pragma: no cover
                import fcntl

                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        except OSError:
            pass
        try:
            handle.close()
        except OSError:
            pass


# ---------------------------------------------------------------------------
# per-file stability state (survives restarts)
# ---------------------------------------------------------------------------


class StateStore:
    """``{relative posix path: {size, mtime_ns, stable_since}}`` on disk."""

    def __init__(self, path: Path, logger: Logger) -> None:
        self.path = path
        self.logger = logger
        self.files: dict[str, dict[str, float]] = {}

    def load(self) -> None:
        if not self.path.is_file():
            return
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            self.logger.warning(
                "state file unreadable (%s); starting with empty state", exc
            )
            return
        files = data.get("files") if isinstance(data, dict) else None
        if not isinstance(files, dict):
            return
        for key, value in files.items():
            if not isinstance(key, str) or not isinstance(value, dict):
                continue
            try:
                self.files[key] = {
                    "size": int(value["size"]),
                    "mtime_ns": int(value["mtime_ns"]),
                    "stable_since": float(value["stable_since"]),
                }
            except (KeyError, TypeError, ValueError):
                continue

    def get(self, key: str) -> dict[str, float] | None:
        return self.files.get(key)

    def set(
        self, key: str, size: int, mtime_ns: int, stable_since: float
    ) -> None:
        self.files[key] = {
            "size": size,
            "mtime_ns": mtime_ns,
            "stable_since": stable_since,
        }

    def remove(self, key: str) -> None:
        self.files.pop(key, None)

    def prune(self, seen: set[str]) -> None:
        for key in list(self.files):
            if key not in seen:
                del self.files[key]

    def save(self) -> None:
        payload = {
            "version": STATE_VERSION,
            "updated": time.strftime("%Y-%m-%d %H:%M:%S"),
            "files": self.files,
        }
        tmp = self.path.with_name(self.path.name + ".tmp")
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp.write_text(
                json.dumps(payload, indent=1, sort_keys=True) + "\n",
                encoding="utf-8",
            )
            os.replace(tmp, self.path)
        except OSError as exc:
            self.logger.warning("cannot write state file %s: %s",
                                self.path, exc)
            try:
                tmp.unlink()
            except OSError:
                pass


# ---------------------------------------------------------------------------
# scanning + staging
# ---------------------------------------------------------------------------


def _norm(path: Path) -> str:
    return os.path.normcase(os.path.abspath(str(path)))


def _is_under(path: Path, root: Path) -> bool:
    """True if ``path`` is ``root`` or below it (case-insensitive)."""
    candidate = _norm(path)
    base = _norm(root)
    return candidate == base or candidate.startswith(base + os.sep)


def _skip_roots(cfg: WatchConfig) -> list[Path]:
    """Directories under ``input`` that must never be scanned as sources.

    ``output`` cannot be inside ``input`` (rejected by ``load_config``), so
    it is not needed here; processed/failed/staging may legitimately live
    inside ``input`` and are pruned when the walk reaches them.
    """
    roots = [cfg.processed_dir, cfg.failed_dir, cfg.staging_dir]
    return [root for root in roots if root is not None]


def scan_input(cfg: WatchConfig, logger: Logger) -> list[Path]:
    """Recursively list video files, pruning internal/hidden directories."""
    if not cfg.input_dir.is_dir():
        logger.error(
            "input directory is missing (deleted or unmounted?): %s",
            cfg.input_dir,
        )
        return []
    skip_roots = _skip_roots(cfg)
    found: list[Path] = []
    try:
        walker = os.walk(cfg.input_dir, followlinks=False)
        for dirpath, dirnames, filenames in walker:
            current = Path(dirpath)
            kept: list[str] = []
            for name in sorted(dirnames):
                if name.startswith("."):
                    continue
                child = current / name
                if any(_is_under(child, root) for root in skip_roots):
                    continue
                kept.append(name)
            dirnames[:] = kept
            for name in sorted(filenames):
                if name.startswith("."):
                    continue
                if Path(name).suffix.lower() in VIDEO_EXTS:
                    found.append(current / name)
    except OSError as exc:
        logger.error("scan failed for %s: %s", cfg.input_dir, exc)
    return sorted(found, key=lambda p: str(p).lower())


def update_stability(
    cfg: WatchConfig,
    candidates: list[Path],
    state: StateStore,
    logger: Logger,
) -> list[Path]:
    """Apply the settle gate; persist per-file state; return ready files."""
    now = time.time()
    ready: list[Path] = []
    seen: set[str] = set()
    for source in candidates:
        try:
            stat = source.stat()
        except OSError as exc:
            logger.warning("cannot stat %s: %s", source, exc)
            continue
        rel = source.relative_to(cfg.input_dir).as_posix()
        seen.add(rel)
        previous = state.get(rel)
        if (
            previous is not None
            and previous["size"] == stat.st_size
            and previous["mtime_ns"] == stat.st_mtime_ns
        ):
            stable_since = previous["stable_since"]
        else:
            stable_since = now
        state.set(rel, stat.st_size, stat.st_mtime_ns, stable_since)
        waited = now - stable_since
        if waited + 1e-9 >= cfg.settle_seconds:
            ready.append(source)
    state.prune(seen)
    state.save()
    return sorted(ready, key=lambda p: str(p).lower())


@dataclass
class StagedFile:
    source: Path
    rel: Path
    staged: Path
    mode: str  # "hardlink" | "copy"
    size: int


def new_pass_root(cfg: WatchConfig) -> Path:
    assert cfg.staging_dir is not None
    stamp = time.strftime("%Y%m%d_%H%M%S")
    root = cfg.staging_dir / f"pass_{stamp}_{os.getpid()}"
    if root.exists():
        root = cfg.staging_dir / (
            f"pass_{stamp}_{os.getpid()}_{int(time.time() * 1000) % 1000:03d}"
        )
    root.mkdir(parents=True, exist_ok=True)
    return root


def stage_ready(
    cfg: WatchConfig,
    ready: list[Path],
    pass_root: Path,
    logger: Logger,
) -> tuple[list[StagedFile], list[str]]:
    """Hardlink (fallback: copy) each ready file into the per-pass root."""
    staged: list[StagedFile] = []
    errors: list[str] = []
    for source in ready:
        rel = source.relative_to(cfg.input_dir)
        target = pass_root / rel
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            how = "hardlink"
            try:
                os.link(source, target)
            except OSError:
                how = "copy"
                shutil.copy2(source, target)
            staged.append(
                StagedFile(
                    source=source,
                    rel=rel,
                    staged=target,
                    mode=how,
                    size=target.stat().st_size,
                )
            )
        except OSError as exc:
            logger.error("staging failed for %s: %s", rel.as_posix(), exc)
            errors.append(rel.as_posix())
    if staged:
        counts = {"hardlink": 0, "copy": 0}
        for item in staged:
            counts[item.mode] += 1
        logger.info(
            "staged %d file(s) into %s (hardlinks=%d copies=%d)",
            len(staged), pass_root,
            counts["hardlink"], counts["copy"],
        )
    return staged, errors


def cleanup_pass_root(pass_root: Path, logger: Logger) -> None:
    if not pass_root.exists():
        return
    shutil.rmtree(pass_root, ignore_errors=True)
    if pass_root.exists():
        logger.warning("could not fully remove staging dir %s", pass_root)


def cleanup_stale_staging(cfg: WatchConfig, logger: Logger) -> None:
    """Remove pass_* dirs left behind by a crashed instance (lock is ours)."""
    assert cfg.staging_dir is not None
    if not cfg.staging_dir.is_dir():
        return
    removed = 0
    try:
        children = list(cfg.staging_dir.iterdir())
    except OSError:
        return
    for child in children:
        if child.is_dir() and child.name.startswith("pass_"):
            shutil.rmtree(child, ignore_errors=True)
            if not child.exists():
                removed += 1
    if removed:
        logger.info("removed %d stale staging dir(s)", removed)


# ---------------------------------------------------------------------------
# 1kt child process
# ---------------------------------------------------------------------------


class ChildStartError(RuntimeError):
    """The 1kt child process could not be started."""


class OneKtRunner:
    """Run 1kt.py, streaming its output to console + log, Ctrl+C aware."""

    def __init__(self, logger: Logger) -> None:
        self.logger = logger
        self._proc: subprocess.Popen[str] | None = None

    def _pump(self, stream: Any) -> None:
        try:
            for raw in stream:
                line = raw.rstrip("\r\n")
                if line:
                    self.logger.child(line)
        except (OSError, ValueError):
            pass
        finally:
            try:
                stream.close()
            except (OSError, ValueError):
                pass

    def _stop_child(self) -> None:
        proc = self._proc
        if proc is None:
            return
        if proc.poll() is not None:
            return
        # The console Ctrl+C is delivered to the whole process group, so the
        # 1kt child normally stops itself (it has its own Ctrl+C handler that
        # also kills its encoder children).  Give it a grace window first.
        try:
            proc.wait(timeout=CHILD_GRACE_SECONDS)
            return
        except subprocess.TimeoutExpired:
            pass
        self.logger.warning(
            "1kt child (pid=%s) did not exit after Ctrl+C; terminating",
            proc.pid,
        )
        try:
            proc.terminate()
        except OSError:
            pass
        try:
            proc.wait(timeout=CHILD_KILL_GRACE_SECONDS)
            return
        except subprocess.TimeoutExpired:
            pass
        self.logger.error("1kt child still alive; killing pid=%s", proc.pid)
        try:
            proc.kill()
        except OSError:
            pass
        try:
            proc.wait(timeout=CHILD_GRACE_SECONDS)
        except subprocess.TimeoutExpired:                # pragma: no cover
            self.logger.error("1kt child could not be reaped")

    def run(self, cmd: list[str]) -> int:
        env = os.environ.copy()
        # The 1kt output contains non-ASCII text; force a stable encoding so
        # the parent can decode it regardless of the console code page.
        env["PYTHONIOENCODING"] = "utf-8"
        self.logger.info("running: %s", subprocess.list2cmdline(cmd))
        try:
            proc = subprocess.Popen(
                cmd,
                cwd=str(ROOT),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
                env=env,
            )
        except OSError as exc:
            raise ChildStartError(str(exc)) from exc
        self._proc = proc
        reader = threading.Thread(
            target=self._pump, args=(proc.stdout,),
            name="1kt-output", daemon=True,
        )
        reader.start()
        try:
            while True:
                try:
                    return proc.wait(timeout=CHILD_POLL_SECONDS)
                except subprocess.TimeoutExpired:
                    continue
        except KeyboardInterrupt:
            self.logger.warning(
                "Ctrl+C: stopping 1kt child (pid=%s)", proc.pid
            )
            self._stop_child()
            raise
        finally:
            self._proc = None
            reader.join(timeout=10.0)
            try:
                if proc.stdout is not None:
                    proc.stdout.close()
            except (OSError, ValueError):
                pass


# ---------------------------------------------------------------------------
# 1kt invocation + outcome mapping
# ---------------------------------------------------------------------------


def build_1kt_command(cfg: WatchConfig, pass_root: Path) -> list[str]:
    cmd = [
        sys.executable,
        str(ROOT / "1kt.py"),
        "--input", str(pass_root),
        "--output", str(cfg.output_dir),
    ]
    if cfg.mode == "encode":
        cmd += ["--encoder", cfg.encoder, "--preset", cfg.preset]
    else:
        # Remux mode is the only lossless container mode this driver offers;
        # --channel-sync is its explicit opt-in for audio alignment.
        cmd += ["--remux", "--channel-sync"]
    if cfg.headless:
        cmd.append("--headless")
    cmd += list(cfg.extra_args)
    return cmd


def _load_failed_paths(
    cfg: WatchConfig, logger: Logger
) -> set[str] | None:
    """Normalised ``source`` paths from ``<output>/logs/failed_files.json``.

    ``None`` means the manifest is absent/unreadable, ``set()`` means it was
    readable but contained no failure records.
    """
    path = cfg.output_dir / "logs" / "failed_files.json"
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        logger.warning("cannot read %s: %s", path, exc)
        return None
    if not isinstance(data, list):
        logger.warning("unexpected failed_files.json shape in %s", path)
        return None
    failed: set[str] = set()
    for record in data:
        source: Any = None
        if isinstance(record, dict):
            source = record.get("source")
        elif isinstance(record, str):
            source = record
        if isinstance(source, str) and source:
            failed.add(_norm(Path(source)))
    return failed


def _load_remux_statuses(
    cfg: WatchConfig, logger: Logger
) -> dict[str, str] | None:
    """``{normalised source: status}`` from ``logs/remux_summary.json``."""
    path = cfg.output_dir / "logs" / "remux_summary.json"
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        logger.warning("cannot read %s: %s", path, exc)
        return None
    results = data.get("results") if isinstance(data, dict) else None
    if not isinstance(results, list):
        logger.warning("unexpected remux_summary.json shape in %s", path)
        return None
    statuses: dict[str, str] = {}
    for record in results:
        if not isinstance(record, dict):
            continue
        source = record.get("source")
        status = record.get("status")
        if isinstance(source, str) and source and isinstance(status, str):
            statuses[_norm(Path(source))] = status
    return statuses


def expected_output(
    cfg: WatchConfig, pass_root: Path, staged: StagedFile
) -> Path:
    """Where 1kt should have written this staged file's final artifact."""
    if cfg.mode == "remux":
        # remux_main keeps the source relative path and extension.
        return cfg.output_dir / staged.rel
    assert cfg.output_dir is not None
    return output_path_for(
        staged.staged, pass_root, cfg.output_dir, cfg.preset, False
    )


def _output_ok(path: Path) -> bool:
    try:
        return path.is_file() and path.stat().st_size > 0
    except OSError:
        return False


@dataclass
class Classification:
    success: list[StagedFile] = field(default_factory=list)
    failed: list[StagedFile] = field(default_factory=list)
    ambiguous: list[StagedFile] = field(default_factory=list)


def classify_pass(
    cfg: WatchConfig,
    pass_root: Path,
    staged: list[StagedFile],
    rc: int,
    logger: Logger,
) -> Classification:
    """Map each staged file to success / failed / ambiguous.

    Primary evidence:
      * encode mode -> ``<output>/logs/failed_files.json``;
      * remux mode  -> ``<output>/logs/remux_summary.json`` (the encode
        failure list is not written by the remux path).
    In both modes a file is only treated as successful when its output
    artifact exists and is non-empty.  A missing manifest is *not* taken as
    "all succeeded": the artifact check is what makes the move safe.
    """
    classification = Classification()
    if cfg.mode == "encode":
        failed_paths = _load_failed_paths(cfg, logger)
        remux_statuses = None
    else:
        failed_paths = None
        remux_statuses = _load_remux_statuses(cfg, logger)

    if cfg.mode == "encode" and failed_paths is None:
        # 1kt only writes failed_files.json when at least one file failed;
        # its absence on a clean rc=0 pass is the normal case.
        message = (
            "failure manifest absent (%s); nothing was recorded as failed, "
            "verifying output artifacts only"
        )
        target = cfg.output_dir / "logs" / "failed_files.json"
        if rc == 0:
            logger.info(message, target)
        else:
            logger.warning(message, target)
    if cfg.mode == "remux" and remux_statuses is None:
        logger.warning(
            "remux summary missing/unreadable (%s); falling back to "
            "output-artifact verification only",
            cfg.output_dir / "logs" / "remux_summary.json",
        )

    for item in staged:
        key = _norm(item.staged)
        status: str | None = None
        if failed_paths is not None and key in failed_paths:
            classification.failed.append(item)
            continue
        if remux_statuses is not None:
            status = remux_statuses.get(key)
            if status == "failed":
                classification.failed.append(item)
                continue
        output = expected_output(cfg, pass_root, item)
        if _output_ok(output):
            classification.success.append(item)
            continue
        if status in ("done", "skipped"):
            logger.warning(
                "remux reports %s for %s but output is missing: %s",
                status, item.rel.as_posix(), output,
            )
        classification.ambiguous.append(item)
        logger.warning(
            "left in input (outcome unproven): %s | rc=%d | expected output "
            "missing: %s",
            item.rel.as_posix(), rc, output,
        )
    return classification


# ---------------------------------------------------------------------------
# moving sources (never overwrite)
# ---------------------------------------------------------------------------


def _unique_destination(point: Path) -> Path:
    if not point.exists():
        return point
    stamp = time.strftime("%Y%m%d_%H%M%S")
    candidate = point.with_name(f"{point.stem}_{stamp}{point.suffix}")
    if not candidate.exists():
        return candidate
    counter = 2
    while True:
        candidate = point.with_name(
            f"{point.stem}_{stamp}_{counter}{point.suffix}"
        )
        if not candidate.exists():
            return candidate
        counter += 1


def move_source(
    cfg: WatchConfig,
    staged: StagedFile,
    destination_root: Path,
    logger: Logger,
) -> Path | None:
    target = _unique_destination(destination_root / staged.rel)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(staged.source), str(target))
        return target
    except OSError as exc:
        logger.error(
            "cannot move %s -> %s: %s",
            staged.source, target, exc,
        )
        return None


# ---------------------------------------------------------------------------
# one pass
# ---------------------------------------------------------------------------


@dataclass
class PassStats:
    candidates: int = 0
    ready: int = 0
    staged: int = 0
    processed: int = 0
    failed: int = 0
    left: int = 0
    rc: int | None = None
    interrupted: bool = False
    fatal: bool = False
    staging_errors: int = 0
    move_errors: int = 0

    @property
    def ok_for_once(self) -> bool:
        return not (
            self.interrupted
            or self.fatal
            or self.staging_errors
            or self.move_errors
        )


def run_pass(
    cfg: WatchConfig,
    logger: Logger,
    state: StateStore,
    runner: OneKtRunner,
    *,
    dry_run: bool,
    pass_no: int,
) -> PassStats:
    stats = PassStats()
    candidates = scan_input(cfg, logger)
    stats.candidates = len(candidates)
    ready = update_stability(cfg, candidates, state, logger)
    stats.ready = len(ready)
    logger.info(
        "scan: candidates=%d ready=%d waiting-for-stability=%d",
        len(candidates), len(ready), len(candidates) - len(ready),
    )
    if not ready:
        logger.info("pass %d: nothing ready", pass_no)
        return stats

    assert cfg.processed_dir is not None
    assert cfg.failed_dir is not None
    pass_root = new_pass_root(cfg)
    try:
        staged, stage_errors = stage_ready(
            cfg, ready, pass_root, logger
        )
        stats.staged = len(staged)
        stats.staging_errors = len(stage_errors)
        if not staged:
            logger.error(
                "staging produced no files (%d error(s)); sources left in "
                "input", stats.staging_errors,
            )
            return stats

        if dry_run:
            for item in staged:
                output = expected_output(cfg, pass_root, item)
                logger.info(
                    "[dry-run] would process %s -> %s (staged via %s)",
                    item.rel.as_posix(), output, item.mode,
                )
                logger.info(
                    "[dry-run] source stays in input: %s", item.rel.as_posix()
                )
            logger.info(
                "[dry-run] %d file(s) would be processed; 1kt not started, "
                "no source moved", len(staged),
            )
            return stats

        try:
            rc = runner.run(build_1kt_command(cfg, pass_root))
        except ChildStartError as exc:
            logger.error("cannot start 1kt: %s", exc)
            stats.fatal = True
            return stats
        stats.rc = rc
        logger.info("1kt finished rc=%d", rc)

        if rc < 0 or rc == 130:
            logger.warning(
                "1kt was interrupted (rc=%d); sources left in input for "
                "retry", rc,
            )
            stats.interrupted = True
            return stats
        if rc not in (0, 1):
            logger.error(
                "1kt failed fatally (rc=%d); sources left in input for "
                "retry; see %s",
                rc, cfg.output_dir / "logs" / "total.log",
            )
            stats.fatal = True
            return stats

        classification = classify_pass(cfg, pass_root, staged, rc, logger)
        for item in classification.success:
            destination = move_source(
                cfg, item, cfg.processed_dir, logger
            )
            if destination is None:
                stats.move_errors += 1
                continue
            state.remove(item.rel.as_posix())
            stats.processed += 1
            logger.info(
                "processed: %s -> %s", item.rel.as_posix(), destination
            )
        for item in classification.failed:
            destination = move_source(cfg, item, cfg.failed_dir, logger)
            if destination is None:
                stats.move_errors += 1
                continue
            state.remove(item.rel.as_posix())
            stats.failed += 1
            logger.info(
                "failed   : %s -> %s", item.rel.as_posix(), destination
            )
        stats.left = len(classification.ambiguous)
    finally:
        cleanup_pass_root(pass_root, logger)
        state.save()
    return stats


def log_pass_summary(logger: Logger, pass_no: int, stats: PassStats) -> None:
    logger.info(
        "pass %d summary | candidates=%d ready=%d staged=%d processed=%d "
        "failed=%d left=%d rc=%s",
        pass_no, stats.candidates, stats.ready, stats.staged,
        stats.processed, stats.failed, stats.left,
        "n/a" if stats.rc is None else stats.rc,
    )


# ---------------------------------------------------------------------------
# CLI / loop
# ---------------------------------------------------------------------------


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="watchfolder.py",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description=(
            "Unattended drop-folder driver for 1KeyTranscoder.\n"
            "Watches the configured 'input' directory, waits until each new "
            "video file is stable, stages the ready files and runs 1kt.py "
            "once per pass. Successful sources move to processed_dir, "
            "failed ones to failed_dir; files with an unproven outcome stay "
            "in input for the next pass. All settings live in the JSON "
            "config file; --config is the only required option.\n"
            "\n"
            "Exit codes: 0 = clean stop/completed pass, 1 = already running "
            "or pass could not be completed safely, 2 = configuration error."
        ),
        epilog=(
            "examples:\n"
            "  python scripts\\watchfolder.py --config "
            "configs\\watchfolder.json\n"
            "  python scripts\\watchfolder.py --config "
            "configs\\watchfolder.json --once\n"
            "  python scripts\\watchfolder.py --config "
            "configs\\watchfolder.json --once --dry-run\n"
            "\n"
            "config keys: input*, output*, encoder, preset, "
            "interval_seconds,\n"
            "  settle_seconds, mode (encode|remux), processed_dir, "
            "failed_dir,\n"
            "  staging_dir, state_file, log_file, extra_args, headless, "
            "single_instance\n"
            "(* = required; relative paths resolve against the config "
            "file's directory.\n"
            "See docs/watchfolder.md for the full schema and semantics.)"
        ),
    )
    parser.add_argument(
        "--config", required=True, metavar="PATH",
        help="Path to the watchfolder JSON config (required).",
    )
    parser.add_argument(
        "--once", action="store_true",
        help="Run exactly one pass and exit (testing/cron-style use).",
    )
    parser.add_argument(
        "--interval", type=float, default=None, metavar="SECONDS",
        help="Override interval_seconds from the config file.",
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help=(
            "Scan and stage ready files, print what would be processed, "
            "then clean staging. 1kt is not started and no source is moved."
        ),
    )
    return parser


def _sigbreak_to_interrupt(_signum: int, _frame: Any) -> None:
    raise KeyboardInterrupt


def _install_signal_handlers() -> None:
    if hasattr(signal, "SIGBREAK"):
        try:
            signal.signal(signal.SIGBREAK, _sigbreak_to_interrupt)
        except (OSError, ValueError):
            pass


def _log_extra_config_problems(cfg: WatchConfig, logger: Logger) -> None:
    for warning in cfg.warnings:
        logger.warning("%s", warning)


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    _install_signal_handlers()
    args = _build_parser().parse_args(argv)

    try:
        cfg = load_config(args.config)
    except ConfigError as exc:
        print(f"[watchfolder] CONFIG ERROR: {exc}", file=sys.stderr)
        return 2
    if args.interval is not None:
        if args.interval < 0.1:
            print(
                "[watchfolder] CONFIG ERROR: --interval must be >= 0.1",
                file=sys.stderr,
            )
            return 2
        cfg.interval_seconds = float(args.interval)

    try:
        cfg.output_dir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        print(
            f"[watchfolder] CONFIG ERROR: cannot create output directory "
            f"{cfg.output_dir}: {exc}",
            file=sys.stderr,
        )
        return 2

    assert cfg.log_file is not None
    assert cfg.state_file is not None
    logger = Logger(cfg.log_file)
    lock: InstanceLock | None = None
    try:
        logger.info("=" * 60)
        logger.info("watchfolder start | pid=%d", os.getpid())
        log_config(cfg, logger)
        _log_extra_config_problems(cfg, logger)

        lock = InstanceLock(cfg)
        if cfg.single_instance:
            if not lock.acquire():
                logger.error(
                    "another watchfolder instance is already running for "
                    "this config (lock: %s); exiting", lock.path,
                )
                return 1
            logger.info("instance lock acquired: %s", lock.path)
            cleanup_stale_staging(cfg, logger)

        state = StateStore(cfg.state_file, logger)
        state.load()
        logger.info("state loaded: %d tracked file(s)", len(state.files))

        runner = OneKtRunner(logger)
        pass_no = 0
        try:
            while True:
                pass_no += 1
                logger.info("-" * 60)
                logger.info("pass %d start", pass_no)
                stats = PassStats()
                try:
                    stats = run_pass(
                        cfg, logger, state, runner,
                        dry_run=args.dry_run, pass_no=pass_no,
                    )
                except KeyboardInterrupt:
                    raise
                except Exception as exc:                # noqa: BLE001
                    logger.error("pass %d crashed: %s", pass_no, exc)
                    logger.error("%s", traceback.format_exc().rstrip())
                    stats.fatal = True
                log_pass_summary(logger, pass_no, stats)
                if args.once:
                    return 0 if stats.ok_for_once else 1
                try:
                    time.sleep(cfg.interval_seconds)
                except KeyboardInterrupt:
                    logger.info("watchfolder stopped by user")
                    return 0
        except KeyboardInterrupt:
            logger.warning("watchfolder interrupted; cleaning up")
            return 0
    finally:
        if lock is not None:
            lock.release()
        logger.info("watchfolder exit")
        logger.close()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:                           # pragma: no cover
        _console_write("[watchfolder] interrupted")
        sys.exit(0)
