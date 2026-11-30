#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""watchfolder 独立套件集成 (thin wrapper).

`tests/watchfolder/test_watchfolder.py` 是自包含 (stdlib-only) 的端到端测试
脚本: 真实 x265 小片段编码 / remux / 失败映射 / settle 状态恢复 / 陈旧
staging 与 lock 恢复 / 配置校验矩阵 / 碰撞改名等。本文件**只**把它作为子
进程运行一次, 把结果折成一条 record —— 不在这里重新实现媒体测试, 避免两
套断言漂移 (媒体/编码细节只维护一处)。

运行时长约 30-60s (含 1kt 的 decode-caps 探测); 子进程超时 300s。
"""

from __future__ import annotations

import subprocess
import sys

from ..paths import ROOT
from ..paths import record
from ..paths import section

SUITE_SCRIPT = ROOT / "tests" / "watchfolder" / "test_watchfolder.py"
TIMEOUT_SECONDS = 300


def l3_watchfolder() -> None:
    """L3: run the standalone watchfolder suite, record one summary row."""
    section("L3 watchfolder (standalone suite)")
    if not SUITE_SCRIPT.is_file():
        record("watchfolder: standalone suite", False,
               f"missing script: {SUITE_SCRIPT}")
        return
    try:
        completed = subprocess.run(
            [sys.executable, str(SUITE_SCRIPT)],
            cwd=str(ROOT),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired:
        record("watchfolder: standalone suite", False,
               f"timeout after {TIMEOUT_SECONDS}s")
        return
    output = completed.stdout or ""
    summary = next(
        (line.strip() for line in reversed(output.splitlines())
         if line.startswith("RESULT:")), "")
    detail = f"rc={completed.returncode}"
    if summary:
        detail += f" | {summary}"
    detail += " | " + " / ".join(output.strip().splitlines()[-3:])
    record("watchfolder: standalone suite",
           completed.returncode == 0,
           detail[:400])
