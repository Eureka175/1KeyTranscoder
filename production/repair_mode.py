#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""`--repair` 模式入口 (归档成品修复, 不重新编码视频)。

实际修复逻辑在 `scripts/archive_repair.py`; 本模块只做 CLI 参数到库调用的
适配, 以及软件路径 job scratch 目录的生命周期管理。
"""
from __future__ import annotations

import argparse
import contextlib
import logging
from pathlib import Path

from core.paths import job_id_for
from core.workdir import gc_job_dir
from production.cli import _repair_jobs


def repair_main(args: argparse.Namespace, input_root: Path,
                output_root: Path) -> int:
    """`1kt.py --repair`: 归档成品自主修复 (不重新编码视频)。"""
    from scripts import archive_repair

    jobs = _repair_jobs(getattr(args, "jobs", "auto"))
    groups = not bool(getattr(args, "repair_no_groups", False))
    accurate = bool(getattr(args, "repair_accurate", False))
    dirs = getattr(args, "repair_dirs", "") or ""
    print(
        f"[REPAIR] 归档修复模式 | input={input_root} output={output_root} "
        f"jobs={jobs} groups={groups} accurate={accurate} "
        f"dirs={dirs or '*'}", flush=True,
    )
    return archive_repair.run_repair(
        str(input_root), str(output_root),
        jobs=jobs, groups=groups, accurate=accurate, dirs=dirs,
        json_dir=getattr(args, "repair_json", "") or "",
        scratch=getattr(args, "repair_scratch", "") or "",
        resume=bool(getattr(args, "repair_resume", False)),
        retry_failed=int(getattr(args, "repair_retry_failed", 1) or 0),
        fix_layout=bool(getattr(args, "repair_fix_layout", False)),
        fix_container=not bool(
            getattr(args, "repair_no_container_fix", False)),
        limit=int(getattr(args, "repair_limit", 0) or 0),
        opt_items=list(getattr(args, "repair_opt", []) or []),
    )


@contextlib.contextmanager
def job_scratch(
    *,
    work_root: Path,
    src: Path,
    keep_work: bool,
    preserve_reports: Path | None,
    logger: logging.Logger,
    file_logger: logging.Logger,
    create: bool = True,
):
    """Bracket one software-path job's scratch directory.

    The software paths compute ``work_dir`` themselves inside each encode
    function, so the lifetime is bracketed here at the dispatch site rather
    than re-indenting a 200-line loop body only to add a ``try/finally``.
    Bracketing the dispatch also covers what a per-``return`` cleanup would
    miss: an exception and a ``KeyboardInterrupt`` both run the exit path.

    ``create=False`` is for the case that does no work at all (an existing
    output is skipped), where creating then deleting a directory is noise.
    """
    job = job_id_for(src)
    work_dir = work_root / job
    if create:
        work_dir.mkdir(parents=True, exist_ok=True)
    try:
        yield work_dir
    finally:
        if create or work_dir.exists():
            gc_job_dir(
                work_dir=work_dir,
                job_id=job,
                preserve_reports=preserve_reports,
                keep_work=keep_work,
                logger=logger,
                file_logger=file_logger,
            )
