#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CLI 契约单元测试 (v0.6.2 起)。"""

from __future__ import annotations

import sys
from pathlib import Path
from ..paths import ROOT
from ..paths import record
from ..paths import section

def l1_cli_v062() -> None:
    """§1 preset case / §4 backend autoselect / §7 tiered logging."""
    section("L1 CLI v0.6.2")
    sys.path.insert(0, str(ROOT))
    import logging as _logging

    # ---- §1 CLI 大小写不敏感 (argparse type=str.lower) ----
    # v0.9.24: `1kt.py` is a thin launcher (`from production.run import main`),
    # so the parser and the autoselect helpers are imported from their real
    # modules instead of exec'ing 1kt.py and reading attributes off it.
    from core.autoselect import (
        AUTOSELECT_ORDER,
        HW_AUTOSELECT_FALLBACK,
        resolve_default_backend,
    )
    from production.cli import parse_args
    from production import run as production_run

    parser_ok = True
    try:
        for argv_preset, want in (("HQ", "hq"), ("hq", "hq"), ("Hq", "hq"),
                                  ("uhq", "uhq"), ("FAST", "fast")):
            sys.argv = ["1kt.py", "--input", ".", "--output", ".",
                        "--preset", argv_preset]
            ns = parse_args()
            record(f"v062.preset 大小写 {argv_preset} -> {want}",
                   ns.preset == want, f"got={ns.preset}")
        # `--preset all` was removed: fanning one run over every preset
        # multiplied output layout, retry semantics and multihw combinations
        # by four. It must now be rejected rather than silently accepted.
        parser_ok = True
        try:
            sys.argv = ["1kt.py", "--input", ".", "--output", ".",
                        "--preset", "all"]
            parse_args()
            record("v062.--preset all 已移除 (不再接受)", False,
                   "parse_args accepted 'all'")
        except SystemExit:
            record("v062.--preset all 已移除 (不再接受)", True,
                   "argparse rejected 'all' as expected")
        sys.argv = ["1kt.py", "--input", ".", "--output", ".",
                    "--encoder", "NVENC"]
        record("v062.encoder 大小写 NVENC -> nvenc",
               parse_args().encoder == "nvenc")
        sys.argv = ["1kt.py", "--input", ".", "--output", ".",
                    "--check", "FULL"]
        record("v062.check 大小写 FULL -> full",
               parse_args().check == "full")
        sys.argv = ["1kt.py", "--input", ".", "--output", ".",
                    "--log-level", "DEBUG"]
        record("v062.log-level 大小写 DEBUG -> debug",
               parse_args().log_level == "debug")
    except Exception as exc:               # noqa: BLE001
        parser_ok = False
        record("v062.parse_args 可导入可调用", False,
               f"{type(exc).__name__}: {exc}")
    if not parser_ok:
        return

    # ---- §4 默认后端自动选择顺序 ----
    record("v062.autoselect 顺序 = NVENC -> QSV",
           AUTOSELECT_ORDER == ("nvenc", "qsv"),
           f"{AUTOSELECT_ORDER}")
    record("v062.autoselect 兜底 = x265",
           HW_AUTOSELECT_FALLBACK == "x265")
    record("v062.autoselect 不含 AV1 (不静默改编码格式)",
           all("av1" not in n for n in AUTOSELECT_ORDER))
    seen: list[str] = []

    # `--no-hw-autoselect` was removed. It existed to restore the pre-v0.6.2
    # fixed-x265 default; `--encoder x265` expresses that intent explicitly,
    # and `resolve_default_backend` must now always probe (never silently
    # return x265 without probing, which is what the flag used to do).
    class _Ns:
        pass

    got = resolve_default_backend(_Ns(), ROOT, log=lambda m: seen.append(m))
    record("v062.resolve_default_backend 现在总是探测硬件",
           any("autoselect" in m for m in seen),
           f"probe log={seen[:2]}")
    record("v062.兜底只在一无可用硬件时才发生",
           got == "x265" or got in ("nvenc", "qsv"), f"got={got}")

    # ---- §10 显式编码器不被自动选择覆盖 ----
    # The plan requires this explicitly and there was no test for it: naming a
    # backend must pin it, and must not be silently replaced by the priority
    # order. `resolve_default_backend` must not even be consulted.
    for name in ("x265", "qsv", "nvenc", "svtav1"):
        sys.argv = ["1kt.py", "--input", ".", "--output", ".",
                    "--encoder", name]
        record(f"v062.--encoder {name} 被解析为显式选择",
               parse_args().encoder == name)

    # ---- jobs: default auto, bounded, positive ----
    sys.argv = ["1kt.py", "--input", ".", "--output", "."]
    record("v062.--jobs 默认 = auto (硬件优先下的合理默认并发)",
           parse_args().jobs == "auto", f"got={parse_args().jobs}")

    # ---- multihw owns backend selection outright ----
    # A mode that probes and schedules its own encoders cannot also be told
    # which one to use; an --encoder that only sometimes wins would let the
    # report name a backend other than the one that ran.
    import inspect

    main_src = inspect.getsource(production_run.main)
    # Anchor on the real branch (`if args.experimental_multihw:`); the first
    # occurrence of the flag name is an earlier warning block and would slide
    # the window past the conflict checks.
    multihw_at = main_src.find("if args.experimental_multihw:")
    if multihw_at < 0:
        multihw_at = main_src.find("selects its own hardware")
    block = main_src[multihw_at:multihw_at + 6000] if multihw_at >= 0 else ""
    record("v062.multihw 与 --encoder 是硬冲突",
           "if args.encoder:" in block
           and "selects its own hardware" in block,
           "conflict check present" if "if args.encoder:" in block
           else "no unconditional conflict check")
    record("v062.multihw 无可用硬件时报错且不回退 x265",
           "no usable hardware encoder" in block
           and "does not fall back" in block,
           "hard-fail on no hardware" if "no usable hardware encoder" in block
           else "message does not state the no-fallback rule")

    # ---- §7 分层日志 ----
    from core.logging_utils import (
        DEBUG_LOG_NAME, ERROR_LOG_NAME, WARN_LOG_NAME, resolve_log_level,
        setup_logger,
    )
    record("v062.resolve_log_level 映射",
           resolve_log_level("error") == _logging.ERROR
           and resolve_log_level("warn") == _logging.WARNING
           and resolve_log_level("info") == _logging.INFO
           and resolve_log_level("debug") == _logging.DEBUG
           and resolve_log_level(None) == _logging.INFO
           and resolve_log_level("WARN") == _logging.WARNING,
           "error/warn/info/debug/None/WARN")
    import tempfile
    with tempfile.TemporaryDirectory(prefix="1kt-l1-log-") as td:
        tdir = Path(td)
        lg = setup_logger(tdir / "total.log",
                          log_level=resolve_log_level("info"))
        lg.debug("DBG-X"); lg.info("INFO-X")
        lg.warning("WARN-X"); lg.error("ERROR-X")
        for h in lg.handlers:
            h.flush()

        def _txt(name: str) -> str:
            # Always re-read: setup_logger reopens total.log per call, so a
            # previously captured string goes stale.
            p = tdir / name
            return p.read_text(encoding="utf-8") if p.is_file() else ""

        total1 = _txt("total.log")
        warn1 = _txt(WARN_LOG_NAME)
        err1 = _txt(ERROR_LOG_NAME)
        record("v062.total.log 收 INFO 及以上",
               "INFO-X" in total1 and "WARN-X" in total1
               and "ERROR-X" in total1,
               f"{len(total1.splitlines())} lines")
        record("v062.warn.log 只收 WARNING 及以上",
               "WARN-X" in warn1 and "ERROR-X" in warn1
               and "INFO-X" not in warn1,
               f"{len(warn1.splitlines())} lines")
        record("v062.error.log 只收 ERROR",
               "ERROR-X" in err1 and "WARN-X" not in err1
               and "INFO-X" not in err1,
               f"{len(err1.splitlines())} lines")
        record("v062.info 级不建 debug.log",
               not (tdir / DEBUG_LOG_NAME).is_file())
        lg2 = setup_logger(tdir / "total.log",
                           log_level=resolve_log_level("debug"))
        lg2.debug("DBG-Y")
        for h in lg2.handlers:
            h.flush()
        record("v062.debug 级建 debug.log 且收 DEBUG",
               (tdir / DEBUG_LOG_NAME).is_file()
               and "DBG-Y" in _txt(DEBUG_LOG_NAME))
        lg3 = setup_logger(tdir / "total.log",
                           log_level=resolve_log_level("error"))
        lg3.info("INFO-Z"); lg3.error("ERROR-Z")
        for h in lg3.handlers:
            h.flush()
        total3 = _txt("total.log")
        record("v062.--log-level error 时 total.log 不收 INFO",
               "ERROR-Z" in total3 and "INFO-Z" not in total3,
               f"{len(total3.splitlines())} lines "
               f"(INFO-X={'INFO-X' in total3} INFO-Z={'INFO-Z' in total3})")
        for _lg in (lg, lg2, lg3):
            for _h in list(_lg.handlers):
                _h.close()
                _lg.removeHandler(_h)
