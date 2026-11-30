#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""默认后端自动选择 (NVENC -> QSV -> x265)。

每个后端都经过真实 `--check-features` 探测, 因此自动选择与执行不可能
互相矛盾。AV1 后端刻意不参与自动选择 (不能静默改变编码格式)。
"""
from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any


AUTOSELECT_ORDER = ("nvenc", "qsv")
HW_AUTOSELECT_FALLBACK = "x265"


def hw_encoders_available(script_dir: Path, log) -> list[str]:
    """Which HEVC hardware encoders are actually usable on this machine?

    A backend counts as available only when its rigaya tool exists *and*
    `--check-features` probes successfully and reports an HEVC section —
    the same probe the run itself uses, so auto-selection and execution
    cannot disagree.
    """
    from core.config import find_hw_tool
    from encoders.caps import probe_backend

    available: list[str] = []
    for name in AUTOSELECT_ORDER:
        exe_name = "NVEncC64.exe" if name == "nvenc" else "QSVEncC64.exe"
        kind = "nvencc" if name == "nvenc" else "qsvencc"
        try:
            tool = find_hw_tool(script_dir, exe_name)
        except Exception as exc:              # noqa: BLE001 - probe only
            log(f"  autoselect: {name} unavailable (tool not found: {exc})")
            continue
        try:
            caps = probe_backend(tool, kind)
        except Exception as exc:              # noqa: BLE001 - probe only
            log(f"  autoselect: {name} unavailable (probe error: {exc})")
            continue
        if caps is None:
            log(f"  autoselect: {name} unavailable (--check-features failed)")
            continue
        hevc = caps.codecs.get("hevc")
        if hevc is None or not (
            hevc.bit10 or hevc.csp_422 or hevc.csp_444 or hevc.bit10_422
        ):
            log(f"  autoselect: {name} unavailable (no HEVC encode support)")
            continue
        available.append(name)
        log(f"  autoselect: {name} available "
            f"(device={caps.device or '?'})")
    return available


def resolve_default_backend(
    args: argparse.Namespace, script_dir: Path, log=print
) -> str:
    """Pick the backend when the user did not name one.

    Priority: NVENC -> QSV -> x265, each gated on a real capability probe.

    ``--no-hw-autoselect`` was removed: it existed to restore the pre-v0.6.2
    fixed-x265 default, and ``--encoder x265`` expresses the same intent
    explicitly without a second flag whose absence had to be probed for.

    NOTE (behaviour boundary, deliberately kept): this only chooses the
    *initial* backend. The existing promise "hardware paths never fall back
    to software encoding" is untouched — a hardware run that fails still
    fails rather than silently re-encoding with x265.
    """
    available = hw_encoders_available(script_dir, log)
    if available:
        return available[0]
    log("  autoselect: no hardware encoder available -> x265 (software)")
    return HW_AUTOSELECT_FALLBACK
