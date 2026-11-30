# Watch folder (unattended drop folder)

`scripts/watchfolder.py` turns a directory into an unattended 1KeyTranscoder
drop folder: copy video files into `watch_input\`, and the watcher waits until
each file has stopped changing, stages the ready files, runs `1kt.py` once per
pass, and moves each source to `watch_processed\` (success) or `watch_failed\`
(failure). It is a thin driver around the normal `1kt.py` pipeline — all
encoding, remux, metadata, audio-alignment and verification behaviour is the
main program's, not a second implementation.

```text
start.bat
  └─ python scripts\watchfolder.py --config configs\watchfolder.json
       └─ python 1kt.py --input <staging> --output <output> ...
```

## Why the driver looks like this

The previous version simply re-ran `1kt.py` over the whole input directory
every N seconds. That had three problems:

1. **Half-written files.** A file copied into the folder was picked up while
   it was still being written; the resulting failure then polluted
   `failed_files.json`.
2. **The whole tree was re-probed every pass.** The main program has resume
   logic, but every pass still walked and probed every source, and files that
   could not be processed were retried forever.
3. **No source lifecycle.** Nothing moved finished or failed sources out of
   the input folder, so a drop folder could not be used as a queue.

The current design therefore has (a) a per-file **stability gate**, (b) a
private **per-pass staging tree** so `1kt.py` only sees this pass's files, and
(c) an explicit **success / failed / ambiguous** outcome that decides where
the source file goes.

## Quick start

The repository ships a sample config at `configs/watchfolder.json` and a
launcher at `start.bat`:

```bat
start.bat                       :: foreground watcher; Ctrl+C stops it
start.bat --once                :: exactly one pass, then exit
start.bat --once --dry-run      :: scan + stage, print the plan, move nothing
```

Drop files into `watch_input\`. Each source moves out of the input folder after
its pass: encoded/remuxed sources go to `watch_processed\`, failures to
`watch_failed\`. Logs are written to `watch_output\watchfolder.log` (plus the
normal `watch_output\logs\` tree produced by `1kt.py`).

## Directory layout

With the shipped sample config (all relative paths resolve against the config
file's directory, `configs/`, so `..` is the repository root):

```text
watch_input\                 drop files here (recursive)
  clipA.MP4
  2026-11-28\clipB.mov
watch_output\                final deliverables, 1kt logs/.1ktwork
  clipA.MP4
  2026-11-28\clipB.MOV
  logs\                      total.log, failed_files.json, ...
  .watch_staging\            per-pass staging root (transient)
  .watch_state.json          per-file stability state (across restarts)
  watchfolder.log            driver log
watch_processed\             sources that produced an output (recursive)
watch_failed\                sources that failed (recursive)
```

The default values (if the optional keys are omitted) put `processed`/`failed`
next to the input directory and `.watch_staging` / `.watch_state.json` /
`watchfolder.log` next to the output directory. The sample config overrides
them to the `watch_*` names shown above.

## Configuration

`--config` is the only required CLI option. The JSON file uses the fields
below; unknown keys (other than keys starting with `_`, which are treated as
comments) are rejected, so typos fail at startup instead of silently running
with defaults.

**Path resolution:** every relative path — `input`, `output`, and all optional
directory/file paths — is resolved against the **directory containing the
config file**, not against the current working directory and not against the
repository root. The shipped `configs/watchfolder.json` therefore uses `../`
to point at the repository root. Paths may be quoted strings and may contain
spaces.

### Schema

| Field | Type | Required | Default | Meaning |
|---|---|---|---|---|
| `input` | string | **yes** | — | Drop folder. Scanned recursively for the project's video extensions. Must exist when the watcher starts. |
| `output` | string | **yes** | — | Output root passed to `1kt.py --output`. Must not be inside `input`. |
| `encoder` | string | no | `"nvenc"` | Encode mode only: one of `x265`, `svtav1`, `nvenc`, `qsv`, `nvenc-av1`, `qsv-av1`. Ignored in remux mode. |
| `preset` | string | no | `"hq"` | Encode mode only: `uhq` / `hq` / `small` / `fast`. Ignored in remux mode. |
| `interval_seconds` | number | no | `60` | Poll interval between passes (>= 0.1). `--interval` overrides it. |
| `settle_seconds` | number | no | `10` | A file is ready only after its size **and** mtime have been unchanged for this long (>= 0). |
| `mode` | string | no | `"encode"` | `"encode"` → normal `1kt.py` encode; `"remux"` → `1kt.py --remux --channel-sync` (the only lossless container mode; there is **no** repair mode here). |
| `processed_dir` | string | no | `<input parent>/processed` | Where successful sources are moved, relative layout preserved. |
| `failed_dir` | string | no | `<input parent>/failed` | Where failed sources are moved, relative layout preserved. |
| `staging_dir` | string | no | `<output parent>/.watch_staging` | Parent of the per-pass staging roots. Must not be the input or output directory; if it is inside `input` it is excluded from scanning (a warning is logged). |
| `state_file` | string | no | `<output parent>/.watch_state.json` | Per-file `(size, mtime_ns, stable_since)` state, so restarts do not reset the settle clock. |
| `log_file` | string | no | `<output parent>/watchfolder.log` | Append-only driver log (console output is mirrored there). |
| `extra_args` | array of string | no | `[]` | Extra arguments appended verbatim to the `1kt.py` command line (see below). |
| `headless` | bool | no | `true` | Pass `--headless` to `1kt.py` (no dashboard window). Set to `false` only when someone is watching the console — the driver is normally unattended. |
| `single_instance` | bool | no | `true` | Take an advisory OS lock per config file; a second instance prints an error and exits `1` (= already running). |
| `_comment*` | any | no | — | Any key starting with `_` is ignored; use them for comments. |

Validation rules that produce a startup error (exit code `2`):

* missing/invalid JSON or unknown keys;
* missing required `input`/`output`, or `input` that is not a directory;
* `input == output`, or `output` inside `input`;
* `processed_dir == failed_dir`, or either one equal to `input`/`output`;
* `staging_dir` equal to `input`/`output`;
* invalid `encoder`/`preset`/`mode`, non-numeric intervals, bad `extra_args`.

### Example: encode mode (shipped sample, abbreviated)

```json
{
  "input": "../watch_input",
  "output": "../watch_output",
  "encoder": "nvenc",
  "preset": "hq",
  "interval_seconds": 60,
  "settle_seconds": 10,
  "extra_args": ["--check", "basic"]
}
```

### Example: remux mode

```json
{
  "input": "../watch_input",
  "output": "../watch_output_remux",
  "mode": "remux",
  "settle_seconds": 15,
  "extra_args": ["--check", "basic"]
}
```

The remux command is always `1kt.py --input <staging> --output <output>
--remux --channel-sync`. `encoder`/`preset` are not passed, and `--encoder`
/`--preset` in `extra_args` is rejected in this mode.

### `extra_args`

`extra_args` is appended **after** the driver's own options, so 1kt's argparse
lets a later scalar option override an earlier one (for example a different
`--check` level). Structural flags that would break the staging contract are
rejected at startup: `--input`, `--output`, `--remux`, `--repair`,
`--retry-list`, `--dji-join`. Typical values:

```json
"extra_args": ["--check", "advanced", "--jobs", "auto"]
"extra_args": ["--scale", "0.5", "--check", "basic"]
```

> Do **not** put `--dry-run` in `extra_args` and expect the driver's move
> logic to work as usual: 1kt then produces no output artifacts, the driver
> cannot prove success and leaves every source in `input` (logged as
> `left=...`). Use the driver's own `--dry-run` flag when you want a dry run.

## Stability gate and state file

Every pass scans `input` recursively for files whose suffix is in
`core.paths.VIDEO_EXTS` (`.mp4`, `.mov`, `.mxf`, `.m2ts`, `.mkv`, …, the same
set the main program uses). These directories/files are never scanned:

* `processed_dir`, `failed_dir`, `staging_dir` and anything inside them
  (only relevant when they are placed under `input`);
* any directory whose name starts with `.` (`.1ktwork`, `.watch_staging`, …);
* hidden files (names starting with `.`), following the same dot-directory
  convention as the rest of the project.

For every candidate the driver records `(size, mtime_ns)` and the wall-clock
time at which that pair was first seen:

```text
unchanged since >= settle_seconds   -> ready, staged in this pass
size or mtime changed               -> stable_since = now, wait again
```

The state is persisted in `state_file` after every scan, so stopping and
restarting the watcher does **not** reset the settle window for files that are
already stable. A change on disk always resets it.

`settle_seconds: 0` means "process on the first scan"; it is intended for
tests and for inputs that are known to be complete (e.g. a folder filled by
another tool before the watcher starts).

## Per-pass staging

1. Every ready file is **hard-linked** into a fresh per-pass staging root
   `<staging_dir>/pass_<YYYYmmdd_HHMMSS>_<pid>/`, preserving its relative path
   under `input`. If the hard link is not possible (different volume, no
   permission), the file is **copied** instead. The source is never moved at
   this point.
2. `1kt.py` runs **once** with `--input <that staging root>`. This guarantees
   1kt only sees this pass's ready files: no half-written file, no file that
   is still settling, no file from a previous pass.
3. After 1kt exits, the staging root is removed (best effort) whether the pass
   succeeded, failed, was interrupted, or something crashed. A crashed
   instance's staging roots are removed at the next start (while the
   single-instance lock is held).

Because the final output path is derived from the file's relative path under
`--input`, the output layout mirrors the input layout exactly as it would for
a direct `1kt.py` run on the input folder.

## 1kt invocation

Encode mode:

```text
<python> 1kt.py --input <staging> --output <output>
                --encoder <encoder> --preset <preset>
                [--headless] <extra_args...>
```

Remux mode:

```text
<python> 1kt.py --input <staging> --output <output> --remux --channel-sync
                [--headless] <extra_args...>
```

The driver uses `sys.executable`, `cwd` = repository root, and streams the
child's combined stdout/stderr to the console and the driver log
(`1kt.py`'s own per-file logs and `logs/total.log` are unchanged).

## Outcome mapping (success / failed / ambiguous)

The hard part of a batch driver is knowing what actually happened, so the
driver combines three evidence sources:

1. **Failure manifests.**
   * encode mode: `<output>/logs/failed_files.json` (written by 1kt when a
     file fails; it records the staging path as `source`);
   * remux mode: `<output>/logs/remux_summary.json` (`results[*].status` is
     `done` / `skipped` / `failed`). The remux path does not write
     `failed_files.json`.
2. **Output artifact check.** The driver computes where 1kt should have put
   the final file and requires a non-empty file there:
   * encode mode: `core.paths.output_path_for()` — same basename, container
     extension by source container (`.MOV` source → `.MOV`, everything else
     → `.MP4`, upper-cased);
   * remux mode: `<output>/<relative path>` (remux keeps the source name and
     extension).
3. **1kt exit code** as a coarse fallback and for fatal/interrupt detection.

Decision table per staged file:

| Evidence | Result |
|---|---|
| listed in `failed_files.json` (encode) or `results[*].status == "failed"` (remux) | **failed** |
| not failed, output artifact exists and is non-empty | **success** |
| not failed, no output artifact | **ambiguous** — source stays in `input`, warning logged |
| remux says `done`/`skipped` but artifact missing | **ambiguous** |
| 1kt exit code < 0 or `130` (interrupted) | **no source is moved** (all stay for retry) |
| 1kt exit code not `0`/`1` (fatal, e.g. config error) | **no source is moved** (all stay for retry) |
| failure manifest missing/unreadable, `rc == 0` | still requires the output artifact — the driver never moves a source on exit code alone |
| failure manifest missing/unreadable, `rc != 0` | artifact check decides; files without an artifact stay in `input` |

> **Deviation from an earlier draft:** the first spec said "missing
> `failed_files.json` + `rc == 0` ⇒ all staged files succeeded". The driver
> deliberately does not do a blanket success in that case; it requires the
> output artifact to exist. A clean all-success run does **not** write
> `failed_files.json` (1kt only writes it when something failed), so this
> fallback would otherwise move skipped/dry-run sources to `processed_dir`
> without an output. The artifact check gives the same result for genuine
> successes and is safe for skips/dry runs.

Ambiguous files are intentionally left in `input`: they are retried on the
next pass (e.g. a transient failure before the manifest was written). Watch
for repeated `left=...` lines in the log if you see one.

## Moving sources, collisions, retry policy

* **success** → source moves to `processed_dir/<relative path>`;
* **failed** → source moves to `failed_dir/<relative path>`;
* parent directories are created as needed;
* **nothing is ever overwritten.** If the destination already exists, a
  `_YYYYMMDD_HHMMSS` stamp is inserted before the suffix
  (`clip.MP4` → `clip_20261128_003347.MP4`); if that also exists, `_2`, `_3`,
  … is appended;
* moving the source happens only **after** the output artifact (and, when
  available, the failure manifest) has been checked;
* **failed files are not retried automatically.** They are moved to
  `failed_dir` and forgotten; re-queue them by copying back to `input`
  (1kt's `--retry-list` is not used by the driver — the driver's jobs are
  per-pass, not per-file retry);
* if a move itself fails (permission, disk), the source stays in `input` and
  the pass reports `move_errors` (exit code `1` in `--once` mode); the next
  pass will re-run the file. Since resume logic skips existing outputs, this
  self-heals without re-encoding.

## Logging

Console **and** an append-only log file (`log_file`, default
`<output parent>/watchfolder.log`), every line timestamped:

* start: resolved config, all effective paths, mode/encoder/preset, timing,
  `extra_args`, `headless`, `single_instance`, config warnings;
* every pass: candidate/ready/unstable counts, staging counts
  (hardlinks/copies), each file moved and its destination, 1kt's own output
  streamed as `1KT` lines, the 1kt exit code, and a summary line
  `pass N summary | candidates=… ready=… staged=… processed=… failed=…
  left=… rc=…`;
* errors: staging/move failures, unreadable manifests, crash tracebacks, and
  every ambiguous (left-in-input) file with the missing artifact path.

1kt's own `total.log`, `failed_files.json`, per-file logs etc. live under
`<output>/logs/` as usual.

## Exit codes

| Code | Meaning |
|---|---|
| `0` | clean stop (Ctrl+C / loop break) or a completed `--once` pass. Per-file failures moved to `failed_dir` are a normal pass outcome and still return `0`. |
| `1` | another instance is already running for this config; or a pass could not be completed safely (1kt fatal, staging error, move error, interrupted child) in `--once` mode. |
| `2` | configuration error (missing/invalid config, bad path, invalid `--interval`). |

In loop mode the process keeps running after per-file failures and after
ambiguous/fatal passes; only Ctrl+C ends it (exit `0`). Watch the log if a
pass reports `fatal`/`left>0`.

## Ctrl+C and interruptions

* Ctrl+C reaches the whole console process group: the `1kt.py` child has its
  own Ctrl+C handler (which kills its encoder children and exits `130`), and
  the driver raises `KeyboardInterrupt`.
* The driver then waits up to 5 s for the child to exit, terminates it if it
  is still alive, kills it after a further grace period, and logs the step —
  no orphan 1kt process and no orphan encoder child is left behind.
* The staging root is removed, no source is moved, all sources stay in
  `input` and are retried on the next start (their output artifacts, if any,
  are picked up by 1kt's resume logic).
* The driver exits `0` on Ctrl+C (this is a requested stop, not an error).
* `--once` interrupted by a signal behaves the same way: staging cleaned,
  sources left, exit `0` when the stop came through `KeyboardInterrupt`.

## Single instance

With `single_instance: true` (default) the driver takes an advisory OS lock
(file `.watchfolder_<hash>.lock` in the output directory, named after a hash
of the config file's absolute path). A second instance with the same config
prints `another watchfolder instance is already running …` and exits `1`;
the OS releases the lock if the process crashes, so a crash never blocks the
folder forever. Two **different** config files may run side by side (lock
names differ), but running two configs on the same output directory is not
supported. Set `single_instance: false` only if you have external
serialization.

## CLI reference

```text
python scripts\watchfolder.py --config PATH [--once] [--interval SECONDS] [--dry-run]
```

| Option | Meaning |
|---|---|
| `--config PATH` | **Required.** Path to the JSON config. |
| `--once` | Run exactly one pass and exit (testing, scheduled one-shots). |
| `--interval SECONDS` | Override `interval_seconds` from the config. |
| `--dry-run` | Scan + stage ready files, print for each file where it would be processed, then remove staging. 1kt is **not** started and **no source is moved**. The settle gate and state file behave normally. |

## `start.bat`

`start.bat` is a thin launcher: it checks that `configs\watchfolder.json`
exists (clear error + `pause` otherwise), creates the sample input/output
folders when missing, prints the paths, then runs
`python scripts\watchfolder.py --config configs\watchfolder.json`. Options
after `start.bat` are forwarded to the script:

```bat
start.bat
start.bat --once
start.bat --once --dry-run
```

Edit behaviour in `configs\watchfolder.json`, not in the batch file.

## Recovery / failure behaviour summary

| Situation | Behaviour |
|---|---|
| file still being copied | not ready; waits until size+mtime are stable for `settle_seconds` |
| new file appears during a 1kt run | picked up by the next pass (staging is per pass) |
| 1kt encodes some files, fails others | successes → `processed_dir`, failures → `failed_dir`; pass exits clean |
| 1kt reports a failure but wrote an output anyway | failure record wins (source → `failed_dir`) |
| 1kt produced no output and no failure record (skip / ambiguous) | source stays in `input`; warning with expected output path |
| 1kt rc `130` / negative / Ctrl+C | no sources moved; staging cleaned; retry next run |
| 1kt fatal rc (e.g. `2`, config error) | no sources moved; error logged; watchdog loops (fix config and restart) |
| staging hardlink fails (different volume) | copy is used; logged as copies=N |
| driver crash | staging roots cleaned at next start under the instance lock; processed/failed moves already done stay done; state file is atomically replaced |
| destination file exists | timestamp/counter suffix added; never overwritten |
| duplicate config instances | second instance exits `1` (see single instance) |

## Tests

> The 101-check suite and the real `start.bat` acceptance are summarised in [testing/v0.9.24-verification-report.md](testing/v0.9.24-verification-report.md).


The tests are a standalone, standard-library-only script (needs `ffmpeg` for
synthetic clips and a working `1kt.py`; ~30 s, 101 checks):

```powershell
python tests\watchfolder\test_watchfolder.py
python tests\watchfolder\test_watchfolder.py --keep        # keep temp tree
python tests\watchfolder\test_watchfolder.py -k remux      # one case
```

Covered: `--help`, config errors (missing/unknown keys), the settle gate
(unstable file untouched + state entry), relative path resolution +
`--dry-run` (no 1kt, no move, staging cleaned), the single-instance lock,
collision-safe destinations, Ctrl+C cleanup semantics (interrupt cleanup +
child reaping), a real tiny x265 encode pass (source → `processed_dir`,
output artifact, `failed_files.json` mapping, log/state assertions), and
remux mode wiring (generic `--remux --channel-sync` pass → `processed_dir`,
`remux_summary.json` status `done`).

Edge cases covered by the same script:

* **settle-state recovery** — a high `settle_seconds` first persists
  `(size, mtime_ns, stable_since)`; a rewritten config with
  `settle_seconds: 0` then observes the preserved clock and treats the file
  as ready (the state is not reset across restarts);
* **stale staging cleanup** — a `pass_*` tree left by a crashed instance is
  removed at the next start (under the instance lock), and the current
  pass's staging root is removed afterwards;
* **stale lock recovery** — a lock *file* from a dead process does not block
  the next start (the advisory OS lock is free); the lock is released again
  when the process exits;
* **config-validation matrix** — missing required keys, wrong value types,
  negative settle, bad `mode`/`encoder`, non-list/structural `extra_args`
  and a missing input directory all exit `2` with `CONFIG ERROR` before
  `1kt` is started;
* **collision-safe real move** — a remux pass whose source would land on an
  existing `processed/<name>` keeps the old file untouched and creates
  `<stem>_<YYYYMMDD_HHMMSS>.<suffix>` instead;
* **remux failure mapping** — a corrupt source in remux mode is moved to
  `failed/` with no output artifact, `remux_summary.json` reports `failed`,
  and a second pass does not retry it (nothing ready, no 1kt child).

The suite prints a PASS/FAIL/SKIP summary and returns `0` only when every
check passed. A thin full-self-test wrapper lives in
`tests/selftest/suites/watchfolder.py` (`l3_watchfolder()`): it runs this
script once as a subprocess and records a single PASS/FAIL row with the
suite's `RESULT:` line.

## Limitations / non-goals

* **No repair mode.** `mode` is `encode` or `remux` only; `--repair` is not
  exposed (run it manually on the output tree).
* **No automatic retry of failed files** and no `--retry-list` integration;
  failures are moved to `failed_dir` and must be re-queued deliberately.
* **Ambiguous files stay in the input folder** and will be retried every
  pass; if a file can never produce an output (e.g. unsupported content that
  1kt skips silently), remove it from `input` manually or check the log.
* Files that are deleted/renamed in `input` are dropped from the state file on
  the next scan; nothing else is tracked.
* Symlinks/junctions are not followed (`os.walk(followlinks=False)`); only
  regular files with a video suffix are staged.
* Hidden files and dot directories are ignored by design (`.1ktwork`,
  `.watch_staging`, partial-download folders, …).
* The driver serialises whole passes; per-file concurrency stays 1kt's
  `--jobs`.
* If you keep `watch_input` / `watch_output` / `watch_processed` /
  `watch_failed` inside the repository, add them (and the lock/state/log
  files) to your local ignore rules — they are runtime data.

## Related

* [DJI Action split recordings](dji-segments.md) — `--dji-join` works in a
  drop folder too (add it to `extra_args`).
* [Archive repair](archive-repair.md) — manually repairing an output tree.
* 1kt.py options — see `python 1kt.py --help` / `python 1kt.py --help-all`.
