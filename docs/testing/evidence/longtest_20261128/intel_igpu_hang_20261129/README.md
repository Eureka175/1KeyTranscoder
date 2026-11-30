# Intel iGPU GPU hang incident (2026-11-29)

## Result

The Intel Arc 140T iGPU OpenCL probe caused a **GPU hang / whole-machine freeze**.
The iGPU stopped displaying and the host rebooted.

- Host: Intel Core Ultra 9 285H
- iGPU: Intel(R) Arc(TM) 140T GPU (16GB), driver 32.0.101.8974, OpenCL 3.0 NEO
- Probe: `work/intel_igpu_probe.py`
  - `dot_batch`, B=32, K=33, L=32768, REPEAT=20
  - local workgroups 64/128/256/512
- Observed: GPU HANG, iGPU output stopped, system freeze
- After reboot: Intel/NVIDIA video controllers report OK, error code 0

## Action

The Intel iGPU OpenCL path is **suspended**. The probe was removed from the
active work directory and preserved here as
`intel_igpu_probe.disabled.py`.

No production code was changed by this experiment. The CUDA/CuPy path and the
accepted C1305/C1306 parity results are unaffected.

## Safe next steps (only after explicit user approval)

1. Do not run long/global-work-size OpenCL kernels on the display-attached iGPU.
2. Use a dedicated headless GPU or a machine where the iGPU is not driving the display.
3. Add a strict watchdog (kernel time limit, kill/reboot path) and use tiny batches
   first; validate driver stability before any benchmark.
4. Prefer an Intel-supported runtime with proper device loss handling after a
   driver update, and never retry the hung kernel unchanged.
