#!/usr/bin/env python3
"""Intel Arc iGPU OpenCL FP32 acceleration probe.

The project's CUDA path uses CuPy/cuFFT.  This probe starts the parallel
exploration for the Intel Arc 140T iGPU: it discovers the Intel OpenCL ICD via
``OCL_ICD_VENDORS`` (the Windows driver does not register the ICD in HKLM on
this host), enumerates the Arc device, and benchmarks a representative batched
normalized-dot kernel against NumPy CPU.

Run:
    python work/intel_igpu_probe.py
"""
from __future__ import annotations

import os
import sys
import tempfile
import time
from pathlib import Path

import numpy as np


def _find_intel_icd() -> Path:
    import glob
    cands = sorted(glob.glob(
        r"C:\Windows\System32\DriverStore\FileRepository\iigd_dch*"
        r"\Intel_OpenCL_ICD64.dll"))
    if not cands:
        raise RuntimeError("Intel OpenCL ICD not found")
    return Path(cands[-1])


def _install_icd_env() -> str:
    tmp = Path(tempfile.mkdtemp(prefix="kts_ocl_icd_"))
    (tmp / "intel.icd").write_text(str(_find_intel_icd()) + "\n",
                                   encoding="ascii")
    os.environ["OCL_ICD_VENDORS"] = str(tmp)
    return str(tmp)


def _kernel_source() -> str:
    return r"""
__kernel void dot_batch(__global const float *a,
                        __global const float *b,
                        __global float *out,
                        const int B, const int K, const int L,
                        const int REPEAT)
{
    const int bk = get_global_id(0);
    if (bk >= B * K) return;
    const int bi = bk / K;
    const int ki = bk % K;
    __local float scratch[512];
    float acc = 0.0f;
    for (int r = 0; r < REPEAT; ++r) {
        float sum = 0.0f;
        for (int i = get_local_id(0); i < L; i += get_local_size(0)) {
            sum += a[bi * L + i] * b[(bi * K + ki) * L + i];
        }
        const int lid = get_local_id(0);
        const int lsz = get_local_size(0);
        scratch[lid] = sum;
        barrier(CLK_LOCAL_MEM_FENCE);
        for (int step = lsz / 2; step > 0; step >>= 1) {
            if (lid < step) scratch[lid] += scratch[lid + step];
            barrier(CLK_LOCAL_MEM_FENCE);
        }
        if (lid == 0) {
            acc += scratch[0];
            barrier(CLK_LOCAL_MEM_FENCE);
        }
        barrier(CLK_LOCAL_MEM_FENCE);
    }
    if (get_local_id(0) == 0) out[bk] = acc;
}
"""


def main() -> int:
    icd_dir = _install_icd_env()
    import pyopencl as cl
    print("pyopencl", cl.VERSION, "icd_dir", icd_dir)
    platforms = cl.get_platforms()
    print("platforms:", [p.name for p in platforms])
    intel = next((p for p in platforms
                  if "Intel" in p.name or "Intel" in p.vendor), None)
    if intel is None:
        print("Intel OpenCL platform not found", file=sys.stderr)
        return 2
    devs = intel.get_devices()
    for d in devs:
        print("device:", d.name)
        print("  version:", d.version)
        print("  units:", d.max_compute_units,
              "max_wg:", d.max_work_group_size,
              "local_mem:", d.local_mem_size)
        print("  global_mem:", d.global_mem_size)
        print("  fp64:", "cl_khr_fp64" in d.extensions)
        print("  extensions:", d.extensions[:400])
    dev = devs[0]
    ctx = cl.Context([dev])
    queue = cl.CommandQueue(ctx)
    src = _kernel_source()
    prog = cl.Program(ctx, src).build()
    kern = prog.dot_batch

    rng = np.random.default_rng(12345)
    B, K, L = 32, 33, 32768
    a = rng.standard_normal((B, L), dtype=np.float32)
    b = rng.standard_normal((B, K, L), dtype=np.float32)
    out = np.zeros((B, K), dtype=np.float32)

    t0 = time.perf_counter()
    mf = cl.mem_flags
    a_buf = cl.Buffer(ctx, mf.READ_ONLY | mf.COPY_HOST_PTR, hostbuf=a)
    b_buf = cl.Buffer(ctx, mf.READ_ONLY | mf.COPY_HOST_PTR, hostbuf=b)
    out_buf = cl.Buffer(ctx, mf.WRITE_ONLY, out.nbytes)
    queue.finish()
    copy_s = time.perf_counter() - t0
    print(f"h2d_setup_s={copy_s:.4f} MB={(a.nbytes+b.nbytes)/1e6:.1f}")

    results = []
    for wg in (64, 128, 256, 512):
        repeat = 20
        # warmup
        kern(queue, (B * K * wg,), (wg,), a_buf, b_buf, out_buf,
             np.int32(B), np.int32(K), np.int32(L), np.int32(repeat))
        queue.finish()
        t0 = time.perf_counter()
        ev = kern(queue, (B * K * wg,), (wg,), a_buf, b_buf, out_buf,
                  np.int32(B), np.int32(K), np.int32(L), np.int32(repeat))
        ev.wait()
        dt = time.perf_counter() - t0
        cl.enqueue_copy(queue, out, out_buf)
        queue.finish()
        gflop = (2.0 * B * K * L * repeat) / 1e9
        results.append((wg, dt, gflop / dt))
        print(f"wg={wg:4d} time={dt:.3f}s {gflop/dt:.2f} GFLOP/s")

    # CPU reference, same work (single BLAS-backed einsum)
    repeat = 20
    t0 = time.perf_counter()
    cpu = np.zeros((B, K), dtype=np.float64)
    for _ in range(repeat):
        cpu += np.einsum("bl,bkl->bk", a.astype(np.float64),
                         b.astype(np.float64))
    dt = time.perf_counter() - t0
    gflop = (2.0 * B * K * L * repeat) / 1e9
    print(f"CPU einsum time={dt:.3f}s {gflop/dt:.2f} GFLOP/s")
    err = float(np.max(np.abs(out - cpu.astype(np.float32) / repeat)))
    print("max_abs_vs_cpu_scaled", err,
          "relative", err / (np.max(np.abs(cpu / repeat)) + 1e-30))
    print("icd_dll:", _find_intel_icd())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
