#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DJI Action 分段连接 (--dji-join) 的批量编排层。

检测/连接/暂存树的实现全部在 core/dji_join.py; 本模块只决定"何时连接"
以及"进程退出时是否保留 staging", 供 1kt 批处理入口使用。
"""
from __future__ import annotations

import argparse
import atexit
import os
import re
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from core.paths import discover_sources
from preservation.gpac import GpacContainerBackend


# ---------------------------------------------------------------------------
# DJI Action split-recording staging (--dji-join, default off)
# ---------------------------------------------------------------------------
#
# 实现全部在 core.dji_join (与独立包装脚本共享同一份逻辑); 这里只决定
# "何时连接" 以及 "把 staging 树交给哪条管线", 不重新实现检测/连接:
#
#   检测分段 -> 单趟 MP4Box -cat -unalign-cat -flat 无损连接
#            -> 第一组就绪即开始编码; 其余组在上一组编码接近完成时后台连接
#            -> 该组交付后立即删除其 joined 源 (--dji-join-keep-temp 除外)
#
# 源目录只读: 未分组的文件用硬链接 (跨卷时 symlink) 进入 staging, 已分组
# 的源文件不会被移动/修改. 峰值落盘 = 当前组 + 下一组 joined (单趟输出,
# 不再有 2x GPAC 临时文件或 3x 按轨中间产物).

#: 本进程当前拥有的 staging 树. 默认 keep=False: 正常/异常退出都清理；
#: 只有 --dji-join-keep-temp 才保留. 运行中/上一组正在校验的 staged 源由
#: ProgressiveStager 自己按组保留, 不经过这里.
_STAGING: dict[str, Any] = {
    "root": None, "stager": None, "keep": False,
}


def _pid_running(pid: int) -> bool:
    """Conservative check used before deleting a stale staging tree."""
    try:
        proc = subprocess.run(
            ["tasklist", "/FI", f"PID eq {pid}", "/NH"],
            capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=10)
        return str(pid) in (proc.stdout or "")
    except Exception:                                  # noqa: BLE001
        return True


def cleanup_stale_staging(
    output_root: Path, *, keep_temp: bool, log: Callable[[str], None],
) -> None:
    """Remove staging trees left by earlier interrupted processes.

    The default --dji-join contract is "no intermediate files".  A hard kill
    cannot run process-exit cleanup, so a later run sweeps old
    ``.dji_join_work_*`` trees once their owner PID is gone.  Trees belonging
    to a still-live process are left alone.
    """
    if keep_temp:
        return
    for child in output_root.glob(".dji_join_work_*"):
        if not child.is_dir():
            continue
        m = re.search(r"_(\d+)$", child.name)
        pid = int(m.group(1)) if m else -1
        if pid > 0 and _pid_running(pid):
            continue
        shutil.rmtree(child, ignore_errors=True)
        log(f"[DJI-JOIN] stale staging removed | {child}")


def prepare_staging(
    *,
    args: argparse.Namespace,
    input_root: Path,
    output_root: Path,
    ffprobe: Path,
    gpac: GpacContainerBackend,
    log: Callable[[str], None],
) -> tuple[Any | None, int | None]:
    """Detect DJI Action split recordings and set up progressive staging.

    Returns ``(stager, exit_code)``:

    * ``(None, None)`` — no split recording detected; caller runs the
      ordinary pipeline over ``input_root`` unchanged.
    * ``(None, 0)`` — ``--dry-run``: detection only, caller stops.
    * ``(stager, None)`` — caller must encode ``stager.sources`` instead of
      rediscovering ``input_root``.  The first group is already joined; the
      remaining groups are joined on demand (one group ahead of the encode)
      and each joined source is reclaimed as soon as it is delivered.

    A failed first join returns ``(None, 2)`` and keeps its partial staging
    tree for inspection; later join failures are reported per group by the
    encode loop and keep the remaining staging.
    """
    from core.dji_join import ProgressiveStager, detect_plan, write_reports

    _keep_temp = bool(getattr(args, "dji_join_keep_temp", False))
    cleanup_stale_staging(output_root, keep_temp=_keep_temp, log=log)
    report_dir = output_root / "logs" / "dji_join"
    sources = discover_sources(input_root)
    log(f"[DJI-JOIN] scan | {len(sources)} source file(s) | {input_root}")
    plan = detect_plan(input_root, sources, ffprobe, log=log)
    if not plan.groups:
        write_reports(report_dir=report_dir, plan=plan)
        log("[DJI-JOIN] no contiguous split recording detected | "
            "ordinary pipeline")
        return None, None

    log(
        f"[DJI-JOIN] detected {plan.joined_count} split group(s) | "
        f"{plan.grouped_source_count} segment(s) -> "
        f"{plan.joined_count} joined source(s) | "
        f"{len(plan.singles)} ungrouped DJI file(s)"
    )
    if getattr(args, "dry_run", False):
        paths = write_reports(report_dir=report_dir, plan=plan)
        log("[DJI-JOIN] dry-run | detection only (no join, no encode) | "
            f"{paths['plan']}")
        return None, 0

    staging_root = output_root / (
        f".dji_join_work_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        f"_{os.getpid()}"
    )
    stager = ProgressiveStager(
        plan=plan,
        staging_root=staging_root,
        gpac=gpac,
        ffprobe=ffprobe,
        log=log,
        keep_temp=bool(getattr(args, "dji_join_keep_temp", False)),
    )
    stager.report_dir = report_dir
    try:
        stager.prepare()
    except Exception as exc:                       # noqa: BLE001
        write_reports(report_dir=report_dir, plan=plan,
                      staging_root=staging_root)
        log(f"[DJI-JOIN] FATAL: join failed | {type(exc).__name__}: {exc}")
        if _keep_temp:
            log(f"[DJI-JOIN] partial staging kept for inspection | {staging_root}")
        else:
            try:
                stager.close(keep=False)
            except Exception:                      # noqa: BLE001
                pass
            shutil.rmtree(staging_root, ignore_errors=True)
            log(f"[DJI-JOIN] partial staging removed | {staging_root}")
        return None, 2

    paths = write_reports(
        report_dir=report_dir,
        plan=plan,
        staging_root=staging_root,
    )
    log(
        f"[DJI-JOIN] progressive staging ready | {len(plan.groups)} group(s), "
        f"first joined | {len(stager.sources)} staged input(s) | "
        f"peak on disk: current + next group only | {staging_root}"
    )
    log(f"[DJI-JOIN] reports | {paths['plan']} | "
        f"{paths.get('joined', 'written at end')}")
    return stager, None


def cleanup_staging() -> None:
    """Remove this process's staging tree unless --dji-join-keep-temp.

    Registered with atexit after mark_staging; active encode/prefetch sources
    remain in place until the pipeline has consumed them.
    """
    root = _STAGING.get("root")
    if root is None or _STAGING.get("keep"):
        return
    stager = _STAGING.get("stager")
    if stager is not None:
        stager.close(keep=False)
    else:
        shutil.rmtree(root, ignore_errors=True)
    _STAGING.update(root=None, stager=None)


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------



def mark_staging(stager: Any) -> None:
    """Remember the live staging tree and clean it on normal process exit."""
    _STAGING.update(
        root=stager.root, stager=stager,
        keep=bool(getattr(stager, "keep_temp", False)))
    atexit.register(cleanup_staging)


def release_staging() -> None:
    """Normal success path: allow removal and remove the staging tree."""
    _STAGING.update(keep=False)
    cleanup_staging()
