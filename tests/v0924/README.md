# v0.9.24 follow-up regression tests

Automated regression coverage added for the v0.9.24 follow-up changes. The
tests are stdlib-only selftest suites (no pytest) and are registered in
`tests/selftest/runner/engine.py` at the `full` level:

| Suite display name | Module / function | Registered in |
| --- | --- | --- |
| `v0.9.24 follow-ups` | `tests/selftest/suites/v0924_followups.py` → `v0924_followups()` | `full` |
| `watchfolder (standalone suite)` | `tests/selftest/suites/watchfolder.py` → `l3_watchfolder()` | `full` |

## Running just the v0.9.24 follow-up suite

```bat
python -c "import sys; sys.path.insert(0, '.'); from tests.selftest.suites.v0924_followups import v0924_followups; v0924_followups(); from tests.selftest import paths; print(sum(r['status'] == 'PASS' for r in paths.RESULTS), '/', len(paths.RESULTS))"
```

Runtime on the development machine: **~2–3 s** (mostly two `1kt.py --help`
subprocess starts plus two 0.2 s lavfi clips). The suite prints PASS/FAIL rows
through `tests.selftest.paths.record`.

Do **not** run the whole `--level full` selftest as a quick check; it includes
real pipeline/encoder integration. Run it only when the full suite is intended.

## What is covered

1. **CLI help (two English views)**
   - `python 1kt.py --help` → rc 0, common options, examples, no CJK.
   - `python 1kt.py --help-all` → rc 0, contains every long option found by
     scanning `production/cli.py` for `add_argument(... "--flag" ...)`
     (`--help` is added manually because it is registered as `"-h", "--help"`),
     examples, no CJK.
2. **Dashboard**
   - `core.dashboard.DashboardStatus` writes `frames` / `total_frames` / `fps`
     / `finished` to its JSON file.
   - `core.dashboard_ui.render()` keeps the in-progress file in the visible
     window (auto-scroll marker `自动跟随当前进行中文件`), shows
     `12,345 / 23,456 frames` and `45.6 fps`, and reaches the queued tail.
3. **Cancellation**
   - `core.cancel.request_stop()` kills a registered child process.
   - `CancelableThreadPoolExecutor` propagates `KeyboardInterrupt` immediately
     (does not join in-flight workers) and sets the process-wide stop flag.
4. **rigaya decode policy** (`encoders.hwdecode.route_decode`)
   - Sony + metadata kept → software, reason `sony_hardware_decode_safety`.
   - Sony + `--no-metadata` → hardware, reason
     `sony_no_metadata_hardware_attempt`.
   - non-Sony → hardware; policy `off` → software.
5. **FFmpeg hardware format conversion** (`encoders.hwdecode_ffmpeg`)
   - Source p010le → output yuv420p resolves a device-side chain
     (`scale_cuda=format=nv12`, `hwdownload,format=nv12`, `format=yuv420p`)
     with no CPU-only `hwdownload` candidate.
   - `plan_decode()` deterministic software fallbacks: no caps → `sw`, and
     `KTS_FFMPEG_HWDECODE=off` → `sw` (`forced_off`).
6. **Creation-time normalization** (`preservation.creation_times`)
   - Two 0.2 s libx264 clips with explicit different `creation_time` metadata;
     `normalize_creation_times()` copies mvhd/tkhd/mdhd times (6 fields) and a
     second call is idempotent.
7. **Gyroflow resource guards** (`preservation.gyroflow`)
   - `_max_bytes()` default 0; `KTS_GYROFLOW_MAX_BYTES=1` makes `check()` return
     `SKIPPED` / `memory_guard` without spawning Gyroflow.
   - `_timeout_sec()` default 3600, env override 123, invalid env → default.
   - `_affinity_mask()` default `None` or positive int;
     `_priority_flag()` default `0x4000` (BELOW_NORMAL), `normal` → 0.

All generated files live under one `tempfile.mkdtemp()` tree which is removed
in a `finally` block; the leftover `core.cancel` state is reset at the end, and
the spawned child process is waited on, so no orphan processes are left behind.
