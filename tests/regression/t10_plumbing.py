#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Batch-entry forwarding matrix + CLI/robustness checks (no video encoding).

This file **never starts an encoder**. The watchfolder checks are config-driven
because v0.9.24 removed watchfolder's long CLI flags: the extra 1kt arguments
now come from the config's `extra_args`, and the forwarding matrix is asserted
through the driver's own API (`load_config()` + `build_1kt_command()`), not by
parsing console output. The end-to-end watchfolder checks are a `--once
--dry-run` pass and a completed real pass on an empty input (no 1kt child).

watchfolder contract under test:

    config default (encode)      -> 1kt argv has --encoder/--preset/--headless
    extra_args ["--channel-sync"] -> argv has exactly one --channel-sync
    mode "remux"                 -> argv has --remux --channel-sync, no
                                    --encoder/--preset
    headless: false              -> argv has no --headless
    extra_args duplicates/structure flags (--remux/--input/...) -> rejected by
                                    load_config() with ConfigError
    --once --dry-run             -> completed pass (rc=0), plan printed, source
                                    stays in input, staging cleaned, no 1kt
    --once (empty input)         -> completed real pass (rc=0, no 1kt child)
    start.bat                    -> thin launcher:
                                    `python scripts\\watchfolder.py --config
                                    "%CONFIG%" %*`, no SYNC/GROUPS/ACCURATE
                                    argument building

The source -> processed/ move needs a real 1kt encode; it is covered by
tests/watchfolder/test_watchfolder.py (real tiny x265 pass), so this file
keeps the historical no-encoder constraint and marks the move as covered
elsewhere instead of faking it here.

v0.9.24 layout migration: the standalone entries moved out of the repository
root (`watchfolder.py` -> `scripts/watchfolder.py`; the CLI parser lives in
`production/cli.py` while `1kt.py` is a thin launcher).  The idempotency /
corrupt-input cases now exercise `--remux --channel-sync` because the old
transparent mode was removed: corrupt inputs must fail gracefully (rc=1, no
half-written output) instead of being byte-copied.

The fixture root is relocatable via `KTS_PLUMBING_ROOT` (default keeps the
original `E:\\1kt_regress_v087`); a missing fixture is reported as
SKIPPED_NO_FIXTURE, never a fake PASS.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = REPO / "work" / "regression_r087" / "out"
FIXTURE_ROOT = Path(
    os.environ.get("KTS_PLUMBING_ROOT", r"E:\1kt_regress_v087"))
WORK = FIXTURE_ROOT / "plumbing"


def _watchfolder_module():
    """Import scripts/watchfolder.py as a module (argv assertions, no encode)."""
    sys.path.insert(0, str(REPO))
    from scripts import watchfolder
    return watchfolder


def write_watchfolder_config(tag: str, *, mode: str = "encode",
                             extra_args: list[str] | None = None,
                             headless: bool = True,
                             settle_seconds: float = 0,
                             interval_seconds: float = 1,
                             input_dir: Path | None = None,
                             output_dir: Path | None = None,
                             ) -> tuple[Path, Path, Path]:
    """Write a per-case watchfolder JSON config under WORK/wf/."""
    wf_root = WORK / "wf"
    inp = input_dir or (wf_root / f"{tag}_in")
    outp = output_dir or (wf_root / f"{tag}_out")
    inp.mkdir(parents=True, exist_ok=True)
    outp.mkdir(parents=True, exist_ok=True)
    config: dict = {
        "input": str(inp),
        "output": str(outp),
        "settle_seconds": settle_seconds,
        "interval_seconds": interval_seconds,
        "extra_args": list(extra_args or []),
    }
    if mode != "encode":
        config["mode"] = mode
    if not headless:
        config["headless"] = False
    cfg_path = wf_root / f"{tag}.json"
    cfg_path.write_text(json.dumps(config, indent=1), encoding="utf-8")
    return cfg_path, inp, outp


def run_watchfolder(*, dry_run: bool = True, tag: str = "run",
                    files: dict[str, bytes] | None = None,
                    config_kwargs: dict | None = None,
                    timeout: int = 600,
                    ) -> tuple[int, str, Path, Path]:
    """Invoke watchfolder.py --config <temp cfg> --once [--dry-run]."""
    cfg_path, inp, outp = write_watchfolder_config(
        tag, **(config_kwargs or {}))
    for name, payload in (files or {}).items():
        target = inp / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)
    cmd = [sys.executable, str(REPO / "scripts" / "watchfolder.py"),
           "--config", str(cfg_path), "--once"]
    if dry_run:
        cmd.append("--dry-run")
    r = subprocess.run(cmd, cwd=str(REPO), stdin=subprocess.DEVNULL,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       text=True, encoding="utf-8", errors="replace",
                       timeout=timeout)
    return r.returncode, (r.stdout or ""), inp, outp


def _argv_after_output(argv: list[str]) -> list[str]:
    """Interesting tail of the 1kt argv: everything after `--output <dir>`."""
    try:
        return argv[argv.index("--output") + 2:]
    except (ValueError, IndexError):
        return list(argv)


def _config_argv(tag: str, **kwargs) -> tuple[list[str], Path, Path]:
    """load_config()+build_1kt_command() for one config (no process, no encode)."""
    cfg_path, inp, outp = write_watchfolder_config(tag, **kwargs)
    wf = _watchfolder_module()
    cfg = wf.load_config(str(cfg_path))
    argv = wf.build_1kt_command(cfg, WORK / "wf" / f"{tag}_staging")
    return _argv_after_output(argv), inp, outp


def _flag_value(tail: list[str], flag: str) -> str | None:
    try:
        return tail[tail.index(flag) + 1]
    except (ValueError, IndexError):
        return None


def check_forwarding() -> dict:
    """Config-driven watchfolder contract (no encoder is ever started)."""
    rows: list[dict] = []

    def row(case: str, expect, got, match: bool, rc: int = 0) -> None:
        rows.append({"case": case, "expect": expect, "got": got,
                     "match": bool(match), "rc": rc})

    # A) default encode config -> encoder/preset/headless on the 1kt argv.
    tail, _inp, _outp = _config_argv("enc_default")
    row("A default encode config",
        expect=["--encoder nvenc", "--preset hq", "--headless"],
        got=tail,
        match=(_flag_value(tail, "--encoder") == "nvenc"
               and _flag_value(tail, "--preset") == "hq"
               and "--headless" in tail
               and "--remux" not in tail
               and "--channel-sync" not in tail))

    # B) extra_args ["--channel-sync"] is forwarded exactly once.
    tail, _inp, _outp = _config_argv(
        "enc_sync", extra_args=["--channel-sync"])
    row("B extra_args --channel-sync forwarded",
        expect=["exactly 1x --channel-sync"], got=tail,
        match=tail.count("--channel-sync") == 1)

    # C) extra_args with groups -> both flags forwarded exactly once.
    tail, _inp, _outp = _config_argv(
        "enc_sync_groups",
        extra_args=["--channel-sync", "--channel-sync-groups"])
    row("C extra_args sync+groups forwarded",
        expect=["--channel-sync", "--channel-sync-groups"], got=tail,
        match=(tail.count("--channel-sync") == 1
               and tail.count("--channel-sync-groups") == 1))

    # D) remux mode -> --remux --channel-sync, no encoder/preset flags.
    tail, _inp, _outp = _config_argv("remux", mode="remux")
    row("D remux mode argv",
        expect=["--remux", "--channel-sync", "no --encoder/--preset"],
        got=tail,
        match=("--remux" in tail
               and tail.count("--channel-sync") == 1
               and "--encoder" not in tail
               and "--preset" not in tail
               and "--headless" in tail))

    # E) headless: false -> the driver must not pass --headless.
    tail, _inp, _outp = _config_argv("enc_noheadless", headless=False)
    row("E headless false omits --headless",
        expect=["no --headless"], got=tail,
        match="--headless" not in tail)

    # F/G/H) structural flags in extra_args are rejected by config validation.
    wf = _watchfolder_module()
    reject_cases = [
        ("F extra_args --remux rejected (remux)", "remux", ["--remux"],
         "--remux"),
        ("G extra_args --remux rejected (encode)", "encode", ["--remux"],
         "--remux"),
        ("H extra_args --input rejected", "encode", ["--input", "elsewhere"],
         "--input"),
    ]
    for case, mode, extra, needle in reject_cases:
        cfg_path, _in, _out = write_watchfolder_config(
            f"reject_{needle.strip('-')}_{mode}", mode=mode,
            extra_args=extra)
        try:
            wf.load_config(str(cfg_path))
            accepted = True
            got = "accepted (unexpected)"
        except wf.ConfigError as exc:
            accepted = False
            got = str(exc)[:200]
        row(case, expect=f"ConfigError mentioning {needle}", got=got,
            match=(not accepted and needle in got))

    # I) end-to-end --once --dry-run: plan printed, source kept, staging clean.
    rc, so, inp, outp = run_watchfolder(
        dry_run=True, tag="dryrun",
        files={"plan.mp4": b"dry-run fixture\n" * 64})
    staging = outp.parent / ".watch_staging"
    leftovers = list(staging.glob("pass_*")) if staging.is_dir() else []
    row("I --once --dry-run completed pass",
        expect=["rc=0", "[dry-run] plan", "source kept", "no 1kt child"],
        got={"rc": rc, "dry_run_lines": so.count("[dry-run]"),
             "source_kept": (inp / "plan.mp4").is_file(),
             "onekt_started": "1kt finished rc" in so},
        match=(rc == 0
               and "[dry-run] would process plan.mp4" in so
               and (inp / "plan.mp4").is_file()
               and "1kt finished rc" not in so
               and not leftovers))

    # J) a completed real pass on an empty input: rc=0, no 1kt child, summary.
    rc, so, _inp, _outp = run_watchfolder(dry_run=False, tag="empty_pass")
    summary_lines = [ln for ln in so.splitlines() if "pass 1 summary" in ln]
    row("J --once completed pass (empty input)",
        expect=["rc=0", "pass 1 summary", "no 1kt child"],
        got={"rc": rc, "summary": summary_lines[-1:] or None,
             "onekt_started": "1kt finished rc" in so},
        match=(rc == 0 and "pass 1 summary" in so
               and "processed=0" in so
               and "1kt finished rc" not in so))

    return {
        "rows": rows,
        "all_match": all(r["match"] for r in rows),
        "move_proof": (
            "success -> processed/ is NOT re-tested here (needs a real 1kt "
            "encode); it is covered by tests/watchfolder/test_watchfolder.py"
        ),
    }


def check_start_bat() -> dict:
    """Assert the new thin-launcher contract (static, the batch file is not run).

    v0.9.24: start.bat no longer builds 1kt arguments from SYNC/GROUPS/ACCURATE
    environment-style switches; it forwards `%*` to the config-driven watcher.
    """
    text = (REPO / "start.bat").read_text(encoding="utf-8", errors="replace")
    rows = {
        "calls python scripts\\watchfolder.py --config":
            "python scripts\\watchfolder.py --config" in text,
        "passes the config path variable": '"%CONFIG%"' in text,
        "forwards extra CLI args (%*)": "%*" in text,
        "config-missing guard prints a clear error":
            'if not exist "%CONFIG%"' in text and "[ERROR]" in text,
        "creates watch_input/watch_output": (
            "watch_input" in text and "watch_output" in text),
        "no SYNC/GROUPS/ACCURATE argument building":
            not re.search(r'set\s+"(SYNC|GROUPS|ACCURATE)=', text)
            and "SYNCARGS" not in text,
        "launcher no longer forwards --encoder/--preset directly":
            "--encoder" not in text and "--preset" not in text,
    }
    return {"rows": rows, "all_match": all(rows.values()),
            "expected_invocation":
                'python scripts\\watchfolder.py --config "%CONFIG%" %*'}


def check_cli_defaults() -> dict:
    sys.path.insert(0, str(REPO))
    # v0.9.24: the parser lives in production/cli.py (1kt.py is a thin entry).
    cli_src = (REPO / "production" / "cli.py").read_text(
        encoding="utf-8", errors="replace")
    entry_src = (REPO / "1kt.py").read_text(
        encoding="utf-8", errors="replace")
    rows = {
        "--channel-sync-groups present": '"--channel-sync-groups"' in cli_src,
        "--channel-sync-group-threshold present":
            '"--channel-sync-group-threshold"' in cli_src,
        "--channel-sync-accurate present":
            '"--channel-sync-accurate"' in cli_src,
        "both default None (so config file wins when absent)":
            cli_src.count("default=None") >= 2,
        # The removed flag may still be NAMED in help/comment prose (explaining
        # the migration); what must be gone is the argparse definition.
        "--channel-sync-transparent removed":
            not re.search(r'add_argument\(\s*["\']--channel-sync-transparent',
                          cli_src)
            and not re.search(r'add_argument\(\s*["\']--channel-sync-transparent',
                              entry_src),
        "1kt.py is a thin launcher":
            "from production.run import main" in entry_src,
    }
    # functional: parse both flags against a real (empty) input dir. A valid
    # parse must reach "0 files", not an argparse error — an argparse error is
    # rc=2 with "unrecognized arguments", which is NOT the same as the exit
    # code the program itself uses for a missing directory.
    empty_in = WORK / "cli_in"
    empty_out = WORK / "cli_out"
    empty_in.mkdir(parents=True, exist_ok=True)
    empty_out.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(
        [sys.executable, str(REPO / "1kt.py"),
         "--input", str(empty_in), "--output", str(empty_out),
         "--channel-sync-groups", "--channel-sync-group-threshold", "1.15",
         "--dry-run", "--headless", "--check", "basic"],
        cwd=str(REPO), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    out = r.stdout or ""
    rows["flags parse (no argparse error)"] = (
        "unrecognized arguments" not in out and r.returncode == 0)
    r2 = subprocess.run(
        [sys.executable, str(REPO / "1kt.py"), "--input", "x",
         "--output", "y", "--check", "bogus"],
        cwd=str(REPO), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    rows["invalid --check rejected"] = r2.returncode == 2
    # v0.9.24: `--channel-sync-transparent` is deleted, not aliased — the
    # parser must reject it as an unknown argument.
    r3 = subprocess.run(
        [sys.executable, str(REPO / "1kt.py"), "--input", "x",
         "--output", "y", "--channel-sync-transparent"],
        cwd=str(REPO), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, text=True, encoding="utf-8",
        errors="replace")
    rows["removed --channel-sync-transparent rejected (rc=2)"] = (
        r3.returncode == 2
        and "unrecognized arguments" in (r3.stdout or ""))
    # `--channel-sync-groups` must imply `--channel-sync` (documented in --help)
    help_txt = subprocess.run(
        [sys.executable, str(REPO / "1kt.py"), "--help"],
        cwd=str(REPO), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, text=True, encoding="utf-8",
        errors="replace").stdout or ""
    rows["help documents groups implies sync"] = (
        "隐含" in help_txt or "implies" in help_txt)
    return {"rows": rows, "all_match": all(rows.values())}


def check_idempotency() -> dict:
    """Second `--remux --channel-sync` run on an existing output must not touch it."""
    run_dir = FIXTURE_ROOT / "E4"
    inp, outp = run_dir / "in", run_dir / "out"
    clip = next(inp.glob("*.MP4"), None) if inp.is_dir() else None
    if clip is None:
        return {"status": "SKIPPED_NO_FIXTURE",
                "why": "E4 run directory absent"}
    dst = outp / clip.name
    if not dst.is_file():
        return {"status": "SKIPPED_NO_FIXTURE",
                "why": "E4 output absent"}
    before = _sha(dst)
    cmd = [sys.executable, str(REPO / "1kt.py"),
           "--input", str(inp), "--output", str(outp),
           "--remux", "--channel-sync", "--check", "full",
           "--headless"]
    r = subprocess.run(cmd, cwd=str(REPO), stdin=subprocess.DEVNULL,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       text=True, encoding="utf-8", errors="replace")
    log = (outp / "logs" / "total.log")
    text = log.read_text(encoding="utf-8", errors="replace") if log.is_file() \
        else (r.stdout or "")
    after = _sha(dst)
    skipped = "[SKIP]" in text
    return {"status": "PASS" if (skipped and before == after) else "FAIL",
            "second_run_rc": r.returncode,
            "log_says_skip": skipped,
            "sha_unchanged": before == after,
            "sha": before[:24]}


def check_broken_inputs() -> dict:
    """Corrupt / empty / non-eligible inputs must degrade, not crash.

    v0.9.24: these run through `--remux --channel-sync` (the old transparent
    mode is gone).  A corrupt container is no longer byte-copied to the
    output: the remux hard check fails, the product deletes the partial
    artifact, retries once and reports `failed` (rc=1).  The assertions below
    encode exactly that — graceful failure with **no** half-written output,
    and the failure counted in `remux_summary.json`.

    Each variant gets its **own** input directory. Sharing one and cleaning it
    between variants silently deleted the next variant's fixture, which shows
    up as "0 files" — a test bug that looks exactly like a product bug.
    """
    base = WORK / "broken"
    if base.exists():
        shutil.rmtree(base, ignore_errors=True)
    rows = []
    variants: list[tuple[str, str, bytes | None, Path | None]] = []

    src_clip = next((FIXTURE_ROOT / "E4" / "in").glob("*.MP4"), None) \
        if (FIXTURE_ROOT / "E4" / "in").is_dir() else None
    if src_clip is not None:
        variants.append(("T1 truncated 4MiB", "truncated.MP4", None,
                         src_clip))
    variants.append(("T2 zero-byte", "empty.MP4", b"", None))
    variants.append(("T3 garbage bytes", "garbage.MP4",
                     b"\x00\x01\x02\x03" * 4096, None))

    for name, fname, payload, head_from in variants:
        stem = Path(fname).stem
        indir = base / f"in_{stem}"
        indir.mkdir(parents=True, exist_ok=True)
        path = indir / fname
        if head_from is not None:
            with head_from.open("rb") as f:
                path.write_bytes(f.read(4 * 1024 * 1024))
        else:
            path.write_bytes(payload)
        outdir = base / f"out_{stem}"
        outdir.mkdir(parents=True, exist_ok=True)
        cmd = [sys.executable, str(REPO / "1kt.py"),
               "--input", str(indir), "--output", str(outdir),
               "--remux", "--channel-sync", "--check", "basic",
               "--headless"]
        r = subprocess.run(cmd, cwd=str(REPO), stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           text=True, encoding="utf-8", errors="replace",
                           timeout=900)
        dst = outdir / fname
        summary_path = outdir / "logs" / "remux_summary.json"
        summary: dict = {}
        if summary_path.is_file():
            try:
                summary = json.loads(summary_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                summary = {}
        rows.append({
            "case": name, "rc": r.returncode,
            "discovered_files": summary.get("files"),
            "failed_files": summary.get("failed"),
            "output_written": dst.is_file(),
            "no_traceback": "Traceback (most recent call last)"
                            not in (r.stdout or ""),
            "hard_fail_reported": "failed" in (r.stdout or "").lower(),
        })
    return {
        "rows": rows,
        "all_ok": all(
            r["no_traceback"]
            and r["rc"] == 1
            and not r["output_written"]
            and r["failed_files"] == 1
            and (r["discovered_files"] or 0) >= 1
            for r in rows
        ),
    }


def _sha(p: Path) -> str:
    import hashlib
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 22), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    WORK.mkdir(parents=True, exist_ok=True)
    only = sys.argv[1] if len(sys.argv) > 1 else ""
    rep: dict = {}
    if not only or only == "forward":
        rep["forwarding"] = check_forwarding()
        print("forwarding:", json.dumps(
            [{k: r.get(k) for k in ("case", "match", "rc")}
             for r in rep["forwarding"]["rows"]], ensure_ascii=False),
            "all_match:", rep["forwarding"]["all_match"],
            "|", rep["forwarding"]["move_proof"])
    if not only or only == "startbat":
        rep["start_bat"] = check_start_bat()
        print("start.bat:", json.dumps(
            rep["start_bat"]["rows"], ensure_ascii=False),
            "ok:", rep["start_bat"]["all_match"])
    if not only or only == "cli":
        rep["cli"] = check_cli_defaults()
        print("cli:", json.dumps(rep["cli"]["rows"], ensure_ascii=False))
    if not only or only == "idem":
        rep["idempotency"] = check_idempotency()
        print("idempotency:", json.dumps(rep["idempotency"],
                                         ensure_ascii=False))
    if not only or only == "broken":
        rep["broken"] = check_broken_inputs()
        print("broken:", json.dumps(rep["broken"], ensure_ascii=False))
    dest = OUT / "plumbing.json"
    prev = {}
    if dest.is_file():
        try:
            prev = json.loads(dest.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            prev = {}
    prev.update(rep)
    dest.write_text(json.dumps(prev, ensure_ascii=False, indent=1),
                    encoding="utf-8")
    print(f"-> {dest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
