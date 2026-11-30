#!/usr/bin/env python3
"""V3 isolated parity harness: CPU frame estimator vs GPU frame estimator.

Compares only the frame list (delay/confidence/nan pattern) for a single
anchor->target pair.  The GPU path uses exact CPU peak selection
(``KTS_GPU_FRAME_PEAK=exact``); surface FFTs stay on CUDA.

Usage:
  python work/v3_gpu_anchor/parity_test.py --ref <raw a0.f32> --tgt <raw a2.f32>
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ.setdefault("KTS_GPU_ALIGN", "fp32")
os.environ.setdefault("KTS_GPU_FRAME_BATCH", "1")
os.environ.setdefault("KTS_GPU_FRAME_PEAK", "exact")
# NVRTC on this Chinese-user host needs an ASCII temp path for CuPy JIT.
if os.name == "nt":
    tmp = Path(r"C:\sp_ascii\tmp")
    try:
        tmp.mkdir(parents=True, exist_ok=True)
        os.environ.setdefault("TMP", str(tmp))
        os.environ.setdefault("TEMP", str(tmp))
    except Exception:
        pass


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", required=True)
    ap.add_argument("--tgt", required=True)
    ap.add_argument("--sample-rate", type=int, default=48000)
    ap.add_argument("--frame-ms", type=float, default=200.0)
    ap.add_argument("--hop-ms", type=float, default=100.0)
    ap.add_argument("--search-ms", type=float, default=80.0)
    ap.add_argument("--cpu-workers", type=int, default=1)
    ap.add_argument("--min-confidence", type=float, default=0.3)
    ap.add_argument("--frame-min-rms-dbfs", type=float, default=-50.0)
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    from core import sync_estimate as se
    from core.gpu_align.frame_est import estimate_frames_gpu

    sample_rate = int(args.sample_rate)
    coarse_rate = 8000
    q = sample_rate // coarse_rate
    frame = int(round(args.frame_ms * sample_rate / 1000.0))
    hop = int(round(args.hop_ms * sample_rate / 1000.0))
    f_c = int(round(args.frame_ms * coarse_rate / 1000.0))
    h_c = int(round(args.hop_ms * coarse_rate / 1000.0))
    s_c = int(math.ceil(args.search_ms * coarse_rate / 1000.0))
    rms_floor = 10.0 ** (args.frame_min_rms_dbfs / 20.0)
    w_half = 8

    ref = Path(args.ref)
    tgt = Path(args.tgt)
    r = se.RawStream(ref, "f32")
    t = se.RawStream(tgt, "f32")
    try:
        n = min(r.shape[0], t.shape[0])
    finally:
        r.close()
        t.close()
    n_frames = 0 if n < frame else (n - frame) // hop + 1
    print(f"n={n} n_frames={n_frames} frame={frame} hop={hop} "
          f"f_c={f_c} s_c={s_c} q={q}")

    t0 = time.perf_counter()
    cpu = se.estimate_pair(
        str(ref), str(tgt), sample_rate=sample_rate,
        search_window_ms=args.search_ms, frame_ms=args.frame_ms,
        hop_ms=args.hop_ms, anchor_segment_seconds=30.0,
        min_confidence=args.min_confidence,
        frame_min_rms_dbfs=args.frame_min_rms_dbfs,
        coarse_rate=coarse_rate, workers=int(args.cpu_workers),
        gpu_frames=False,
    )
    cpu_s = time.perf_counter() - t0
    print(f"CPU total={cpu_s:.3f}s usable={cpu.usable_frames} "
          f"conf={cpu.confidence:.4f} delay={cpu.delay_samples}")

    t0 = time.perf_counter()
    ref_stream = se.open_source(str(ref), "f32")
    tgt_stream = se.open_source(str(tgt), "f32")
    try:
        gpu_frames, gstats = estimate_frames_gpu(
            ref_stream, tgt_stream, sample_rate=sample_rate,
            storage_dtype="f32",
            k_lo=0, k_hi=n_frames, frame=frame, hop=hop, h_c=h_c, f_c=f_c,
            s_c=s_c, w_half=w_half, q=q,
            min_confidence=args.min_confidence, rms_floor=rms_floor)
    finally:
        ref_stream.close()
        tgt_stream.close()
    gpu_s = time.perf_counter() - t0
    if gpu_frames is None:
        print("GPU failed:", json.dumps(gstats, ensure_ascii=False))
        return 2
    print(f"GPU total={gpu_s:.3f}s frames={len(gpu_frames)} "
          f"stats={json.dumps(gstats, ensure_ascii=False)}")

    cf = cpu.frames
    gf = gpu_frames
    if len(cf) != len(gf):
        print(f"FRAME COUNT MISMATCH cpu={len(cf)} gpu={len(gf)}")
        return 3
    delay_bad = 0
    conf_bad = 0
    max_delay = 0.0
    max_conf = 0.0
    for i, (a, b) in enumerate(zip(cf, gf)):
        ad, bd = float(a.delay_samples), float(b.delay_samples)
        an = ad != ad
        bn = bd != bd
        if an != bn:
            delay_bad += 1
            continue
        if not an:
            max_delay = max(max_delay, abs(ad - bd))
            if abs(ad - bd) > 1e-9:
                delay_bad += 1
        ac, bc = float(a.confidence), float(b.confidence)
        max_conf = max(max_conf, abs(ac - bc))
        if abs(ac - bc) > 1e-9:
            conf_bad += 1
    result = {
        "ref": str(ref), "tgt": str(tgt), "n_frames": n_frames,
        "cpu_s": cpu_s, "gpu_s": gpu_s, "gpu_stats": gstats,
        "cpu_usable": cpu.usable_frames, "cpu_conf": cpu.confidence,
        "cpu_delay": cpu.delay_samples,
        "delay_bad": delay_bad, "conf_bad": conf_bad,
        "max_delay_diff": max_delay, "max_conf_diff": max_conf,
        "parity": delay_bad == 0 and conf_bad == 0,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if args.out:
        Path(args.out).write_text(
            json.dumps(result, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8")
    return 0 if result["parity"] else 4


if __name__ == "__main__":
    raise SystemExit(main())
