#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""GPU batch polarity voting for long-take align.

The CPU implementation in ``core.long_take.detect_polarity`` evaluates, for
every 60 s window, the signed correlation of the anchor centre segment against
the target at lags ``-16..+16``.  Windows are independent; this module batches
the exact same arithmetic (segment mean removal, L2 normalisation and dot
products) on the GPU and only returns the vote summary.

If CUDA/CuPy is unavailable, or the a run has no GPU session, the caller falls
back to the CPU path.  Statistics are ``BatchStats`` records for the run-level
metrics file.
"""
from __future__ import annotations

import os
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Mapping

import numpy as np

from .backend import GpuBackend
from .precision import Policy, Precision
from .types import BatchStats

__all__ = ["detect_polarity_gpu"]


def _ensure_ascii_temp() -> None:
    """Keep NVRTC's temp source path ASCII on the Chinese-user dev host.

    CuPy JITs elementwise kernels with NVRTC, which fails when TMP/TEMP (or
    the user profile) contains non-ASCII characters.  backend.py already
    creates the ``C:\\sp_ascii`` junction for headers; point tempfile there as
    well so the polarity kernels can compile on this machine.
    """
    if os.name != "nt":
        return
    cur = os.environ.get("TMP") or os.environ.get("TEMP") or ""
    if cur and cur.isascii():
        return
    base = "C:\\sp_ascii\\tmp"
    try:
        os.makedirs(base, exist_ok=True)
        os.environ["TMP"] = base
        os.environ["TEMP"] = base
    except Exception:                                  # noqa: BLE001
        pass


def _raw_length(path: Path, storage_dtype: str) -> int:
    return int(Path(path).stat().st_size) // (4 if storage_dtype == "f32" else 8)


def _read_raw(path: Path, storage_dtype: str, start: int,
              count: int) -> np.ndarray:
    """Bounded raw PCM read, zero-padded exactly like long_take._read_raw."""
    item = 4 if storage_dtype == "f32" else 8
    dtype = np.dtype("<f4") if item == 4 else np.dtype("<f8")
    out = np.zeros(max(0, int(count)), dtype=dtype)
    lo = max(0, int(start))
    hi = min(_raw_length(path, storage_dtype), int(start) + int(count))
    if hi > lo:
        with open(path, "rb") as fh:
            fh.seek(lo * item)
            raw = fh.read((hi - lo) * item)
        out[lo - int(start): lo - int(start) + (hi - lo)] = np.frombuffer(
            raw, dtype=dtype)
    return out


def _gpu_stats(engine_stats: list[BatchStats], ctx: Any) -> None:
    if ctx is None:
        return
    try:
        for st in engine_stats:
            ctx.metrics.record_batch(st)
    except Exception:                                  # noqa: BLE001
        pass


def detect_polarity_gpu(
    anchor_raw: Path,
    target_raw: Path,
    *,
    sample_rate: int,
    storage_dtype: str = "f32",
    profile: Mapping[str, Any] | None = None,
    backend: GpuBackend | None = None,
    policy: Policy | None = None,
    ctx: Any = None,
) -> dict[str, Any] | None:
    """GPU polarity vote; returns None whenever the CPU path should run."""
    if os.environ.get("KTS_GPU_POLARITY", "0").strip().lower() in (
            "", "0", "off", "false", "no"):
        return None
    _ensure_ascii_temp()
    if backend is None:
        try:
            from . import runtime as _runtime
            ctx = ctx or _runtime.current_run()
            if ctx is None:
                return None
            sess = ctx.session()
            if sess is None:
                return None
            backend = sess.backend
            policy = sess.policy
        except Exception:                              # noqa: BLE001
            return None
    if backend is None:
        return None
    prof = dict(profile or {})
    anchor_path = Path(anchor_raw)
    target_path = Path(target_raw)
    n = min(_raw_length(anchor_path, storage_dtype),
            _raw_length(target_path, storage_dtype))
    win = max(1, int(round(float(prof.get(
        "polarity_window_seconds", 60.0)) * sample_rate)))
    hop = max(1, int(round(float(prof.get(
        "polarity_hop_seconds", 30.0)) * sample_rate)))
    radius = int(prof.get("polarity_peak_radius_samples", 16))
    seg = max(1, int(round(2.0 * sample_rate)))
    min_abs = float(prof.get("polarity_min_abs_cc", 0.25))
    starts = list(range(0, max(1, n - win), hop))
    if not starts:
        return {"votes": 0, "negative": 0, "negative_ratio": 0.0,
                "median_abs_cc": 0.0, "flip": False}
    chunk = max(1, int(os.environ.get("KTS_GPU_POLARITY_BATCH", "8") or 8))
    cp = backend.cp
    compute = (cp.float32 if (policy is None
                              or policy.precision is Precision.FP32)
               else cp.float64)
    dtype_name = np.dtype(compute).name
    host_dtype = np.float32 if dtype_name == "float32" else np.float64
    # On HDD-backed work files, random per-window open/seek can dominate the
    # tiny GPU compute.  For normal 80-min mono tracks (~0.9 GB f32 each) a
    # sequential load plus in-RAM slicing is faster; larger inputs keep the
    # bounded-read path.
    _load_arrays = os.environ.get(
        "KTS_GPU_POLARITY_LOAD", "1").strip().lower() not in (
            "", "0", "off", "false", "no")
    anchor_data: np.ndarray | None = None
    target_data: np.ndarray | None = None
    if _load_arrays:
        try:
            item = 4 if storage_dtype == "f32" else 8
            if (n * item <= 2_600_000_000
                    and os.path.getsize(anchor_path) <= 2_600_000_000
                    and os.path.getsize(target_path) <= 2_600_000_000):
                anchor_data = np.fromfile(anchor_path, dtype=host_dtype)
                target_data = np.fromfile(target_path, dtype=host_dtype)
                if (anchor_data.size < n or target_data.size < n):
                    anchor_data = target_data = None
        except Exception:                              # noqa: BLE001
            anchor_data = target_data = None

    def _slice(data: np.ndarray, start: int, count: int) -> np.ndarray:
        out = np.zeros(max(0, int(count)), dtype=host_dtype)
        lo = max(0, int(start))
        hi = min(data.size, int(start) + int(count))
        if hi > lo:
            out[lo - int(start): lo - int(start) + (hi - lo)] = data[lo:hi]
        return out

    # Prefetch all window segments in parallel: the GPU path otherwise pays
    # hundreds of serial file opens (the CPU path hid that with its 8 workers).
    a_all = np.empty((len(starts), seg), dtype=host_dtype)
    b_all = np.empty((len(starts), seg + 2 * radius), dtype=host_dtype)

    def _prefetch_one(j: int) -> None:
        s = starts[j]
        c0 = s + win // 2 - seg // 2
        if anchor_data is not None and target_data is not None:
            a_all[j] = _slice(anchor_data, c0, seg)
            b_all[j] = _slice(target_data, c0 - radius,
                              seg + 2 * radius)
            return
        a_all[j] = _read_raw(anchor_path, storage_dtype, c0, seg)
        b_all[j] = _read_raw(target_path, storage_dtype,
                             c0 - radius, seg + 2 * radius)

    if len(starts) > 1:
        with ThreadPoolExecutor(max_workers=min(8, len(starts))) as ex:
            list(ex.map(_prefetch_one, range(len(starts))))
    else:
        _prefetch_one(0)
    votes = 0
    negative = 0
    ccs: list[float] = []
    stats: list[BatchStats] = []
    try:
        with backend.lock:
            for lo in range(0, len(starts), chunk):
                hi = min(len(starts), lo + chunk)
                part = starts[lo:hi]
                t0 = time.perf_counter()
                a_host = a_all[lo:hi]
                b_host = b_all[lo:hi]
                a = cp.asarray(a_host, dtype=compute)
                b = cp.asarray(b_host, dtype=compute)
                # lag -radius+k is b[:, k : k+seg] (b starts at c0-radius).
                bt = cp.stack([b[:, k:k + seg]
                               for k in range(2 * radius + 1)], axis=1)
                a = a - a.mean(axis=1, keepdims=True)
                bt = bt - bt.mean(axis=2, keepdims=True)
                na = cp.linalg.norm(a, axis=1)
                nb = cp.linalg.norm(bt, axis=2)
                dots = cp.einsum("bs,bks->bk", a, bt)
                den = na[:, None] * nb
                valid = den > 1e-12
                cc = dots / cp.where(valid, den, 1.0)
                abscc = cp.where(valid, cp.abs(cc), -1.0)
                idx = cp.argmax(abscc, axis=1)
                ar = cp.arange(len(part))
                best_abs = abscc[ar, idx]
                best_cc = cc[ar, idx]
                abs_np = cp.asnumpy(best_abs)
                cc_np = cp.asnumpy(best_cc)
                for j in range(len(part)):
                    if not np.isfinite(abs_np[j]) or abs_np[j] < min_abs:
                        continue
                    votes += 1
                    ccs.append(float(abs_np[j]))
                    if float(cc_np[j]) < 0.0:
                        negative += 1
                stats.append(BatchStats(
                    kernel="polarity", dtype=dtype_name,
                    batch=len(part), nfft=seg, items=len(part),
                    gpu_ms=(time.perf_counter() - t0) * 1000.0))
            _gpu_stats(stats, ctx)
            del a, b, bt
    except Exception:                                  # noqa: BLE001
        if os.environ.get("KTS_GPU_POLARITY_DEBUG", "").strip() not in (
                "", "0", "off", "false", "no"):
            raise
        return None
    negative_ratio = (negative / votes) if votes else 0.0
    median_abs = float(np.median(ccs)) if ccs else 0.0
    flip = (
        votes > 0
        and negative_ratio >= float(prof.get("polarity_flip_negative_ratio",
                                            0.8))
        and median_abs >= float(prof.get("polarity_min_abs_cc", 0.25))
    )
    return {
        "votes": votes,
        "negative": negative,
        "negative_ratio": negative_ratio,
        "median_abs_cc": median_abs,
        "flip": bool(flip),
        "gpu": True,
    }
