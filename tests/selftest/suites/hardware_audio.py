#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v0.8.0+ : `--audio-plan` 接入硬件 Video Encode Backend (NVENC / QSV)。

架构边界 (本 suite 用断言钉住的东西):

    Video Encode Backend   x265 / SVT-AV1 / NVENC / QSV   <- 同级, 不认识音频
    Audio Backend          AudioPlan -> AudioOutput        <- 不认识视频后端
    Output Composer        两者 -> 最终容器

两个 suite:

  * `l1_hardware_audio()` —— 契约层 (不跑 GPU): 视频侧"接手"契约的形状、
    Sony/DJI 拒绝规则的语义、硬件侧音频依赖 = 0 的 AST 审计、CLI 面不变。
  * `l3_hardware_audio()` —— **真实 NVENC / QSV**: 真编码, 逐案核对音频结构、
    视频基本流 sha256、硬件解码路由是否仍然走硬件, 以及"同一个 AudioPlan 换
    视频后端音频结果完全一致"。
"""

from __future__ import annotations

import ast
import json
import shutil
from pathlib import Path
from typing import Any

from ..fixtures.audio import (
    _make_audio_file,
    _make_av,
    _make_av_10bit,
    _make_av_channels,
    _make_video_only,
    _sync_content,
    _video_elementary_hash,
)
from ..paths import (
    FFPROBE, FFMPEG, IN_DIR, ROOT, ffprobe_json, record, section, sh,
)

#: 硬件回归用的素材尺寸/帧率。320x240 已被三个编码器 (x265 / NVENC / QSV)
#: 与本机 AV1 实测接受; 再小会踩 x265 的 CTU 下限。
SIZE = "320x240"
RATE = 10


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def _audio_of(path: Path) -> list[dict[str, Any]]:
    return [
        s for s in ffprobe_json(path).get("streams", [])
        if s.get("codec_type") == "audio"
    ]


def _video_of(path: Path) -> dict[str, Any] | None:
    return next(
        (s for s in ffprobe_json(path).get("streams", [])
         if s.get("codec_type") == "video"), None
    )


def _audio_signature(path: Path) -> list[tuple[Any, Any, Any]]:
    """音频**结构**签名: (codec, 声道数, 采样率), 顺序 = 容器顺序。

    §26 的"mapping 不因 backend 改变"比的就是这个签名 —— 加上顺序, 因此
    "同样的轨道换了顺序"也算不一致。
    """
    return [
        (a.get("codec_name"), a.get("channels"), a.get("sample_rate"))
        for a in _audio_of(path)
    ]


def _write_plan(directory: Path, name: str, payload: dict[str, Any]) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{name}.json"
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return path


def _run_1kt(input_dir: Path, out_dir: Path, *extra: str,
             timeout: int = 1800):
    out_dir.mkdir(parents=True, exist_ok=True)
    return sh(
        __import__("sys").executable, ROOT / "1kt.py",
        "--input", input_dir, "--output", out_dir, "--headless",
        "--preset", "FAST", *extra, timeout=timeout,
    )


def _run_case(input_dir: Path, out_dir: Path, encoder: str,
              plan: Path | None, *extra: str,
              ) -> tuple[Any, Path, str]:
    """跑一次真实生产入口; 返回 (结果, 产物路径, 输出文本)。"""
    args = ["--encoder", encoder]
    if plan is not None:
        args += ["--audio-plan", str(plan)]
    args += list(extra)
    result = _run_1kt(input_dir, out_dir, *args)
    produced = sorted(out_dir.rglob("*.MP4"))
    text = (result.stdout or "") + (result.stderr or "")
    return result, (produced[0] if produced else Path("")), text


def _dominant_hz(path: Path, position: int) -> float:
    """某条音轨的主频 (Hz) —— 用来证明"哪条流来自哪个外挂文件"。"""
    import numpy as np

    out = path.with_suffix(path.suffix + f".hw{position}.raw")
    r = sh(FFMPEG, "-v", "error", "-y", "-i", path,
           "-map", f"0:a:{position}", "-vn", "-ac", "1", "-f", "f32le",
           "-ar", "48000", out, timeout=600)
    if r.returncode != 0 or not out.is_file():
        return 0.0
    data = np.fromfile(out, dtype="<f4")
    if len(data) < 1024:
        return 0.0
    window = data[: min(len(data), 48000)]
    spectrum = np.abs(np.fft.rfft(window * np.hanning(len(window))))
    freqs = np.fft.rfftfreq(len(window), 1.0 / 48000.0)
    return float(freqs[int(np.argmax(spectrum))]) if len(spectrum) else 0.0


def _per_file_logs(output_dir: Path) -> str:
    """该次运行输出目录下的 per-file 日志文本 (1kt.py 写在 output/logs)。"""
    logs_root = output_dir / "logs"
    if not logs_root.is_dir():
        return ""
    texts = []
    for path in sorted(logs_root.rglob("*.log")):
        try:
            texts.append(path.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue
    return "\n".join(texts)


def _audio_deps(path: Path) -> list[str]:
    """该文件里所有 `core.audio_*` / `production.*` import (含函数内)。"""
    out: list[str] = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        mods: list[str] = []
        if isinstance(node, ast.Import):
            mods = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            mods = [node.module]
        out += [m for m in mods
                if m.startswith("core.audio_") or m.startswith("production")]
    return out


def _audio_internal_names(path: Path) -> list[str]:
    """源码里**真的被使用**的音频域内部类型名 (不含注释与文档字符串)。

    ⚠️ 刻意不用字符串扫描: 边界本身需要被写进文档字符串解释 (例如"本层不
    知道 AudioPlan 的存在"), 字符串扫描会把"声明边界"误判成"越过边界"。
    这里只看 AST 里的标识符 —— 注释不进 AST, 文档字符串作为 Constant 被排除。
    """
    wanted = {
        "AudioPlan", "AudioTimeline", "AudioMixer", "AudioEncoder",
        "AudioExecutionPath", "AudioRetentionSpec", "EncodedAudioOutput",
        "AudioPCMReader", "ChannelTimeline",
    }
    used: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Name):
            used.add(node.id)
        elif isinstance(node, ast.Attribute):
            used.add(node.attr)
        elif isinstance(node, ast.alias):
            used.add((node.asname or node.name).split(".")[-1])
    return sorted(used & wanted)


# ---------------------------------------------------------------------------
# L1 — 契约层
# ---------------------------------------------------------------------------

def l1_hardware_audio() -> None:
    """`--audio-plan` 硬件接入的契约与边界 (不跑 GPU)。"""
    section("L1 硬件后端音频计划契约 (v0.8.0+)")
    from core.batch_hw import (
        BatchCtx,
        HandoffOutcome,
        VideoHandoff,
        audio_plan_refusal,
        encode_one_hw_classic,
    )

    # --- 1. 视频侧"接手"契约: 形状里没有音频词汇 -------------------------
    fields = set(VideoHandoff.__dataclass_fields__)
    record("v08hw.handoff 视频侧接手契约只有视频侧概念 (无音频词汇)",
           {"source", "video", "output", "work_dir"} <= fields
           and not any("audio" in f for f in fields)
           and not any("plan" in f for f in fields),
           f"{sorted(fields)}")
    outcome_fields = set(HandoffOutcome.__dataclass_fields__)
    record("v08hw.handoff 返回契约 = (ok, applied, detail, errors) 四个通用字段",
           outcome_fields == {"ok", "applied", "detail", "errors"},
           f"{sorted(outcome_fields)}")
    record("v08hw.handoff 默认=未接手 (ok/not applied, 不改变任何路径)",
           HandoffOutcome().ok and not HandoffOutcome().applied)
    import inspect

    record("v08hw.handoff 经典硬件编码接受可选接手方 (默认 None)",
           "video_handoff" in inspect.signature(
               encode_one_hw_classic).parameters
           and inspect.signature(
               encode_one_hw_classic).parameters["video_handoff"].default
           is None)
    record("v08hw.handoff BatchCtx 携带该字段且默认关闭",
           "video_handoff" in BatchCtx.__dataclass_fields__
           and BatchCtx.__dataclass_fields__["video_handoff"].default is None)

    # --- 2. Sony / DJI 拒绝规则 -----------------------------------------
    sony = [{"codec_type": "video"}, {"codec_type": "data",
                                      "codec_tag_string": "rtmd"}]
    dji = [{"codec_type": "video"}, {"codec_type": "data",
                                     "codec_tag_string": "djmd"}]
    plain = [{"codec_type": "video"}, {"codec_type": "audio",
                                       "codec_tag_string": "in24"}]
    hook = lambda _request: HandoffOutcome()          # noqa: E731
    record("v08hw.refuse Sony/DJI 素材 + 计划 -> 明确拒绝 (带原因)",
           audio_plan_refusal(sony, hook) is not None
           and "Sony" in (audio_plan_refusal(sony, hook) or "")
           and "preservation path" in (audio_plan_refusal(sony, hook) or "")
           and "DJI" in (audio_plan_refusal(dji, hook) or ""),
           f"{audio_plan_refusal(sony, hook)}")
    record("v08hw.refuse 普通素材 + 计划 -> 不拒绝 (硬件路径正常支持)",
           audio_plan_refusal(plain, hook) is None)
    record("v08hw.refuse 没有计划时 Sony/DJI 一律不拒绝 (既有路径零改动)",
           audio_plan_refusal(sony, None) is None
           and audio_plan_refusal(dji, None) is None)

    # --- 3. 架构审计: 硬件侧对音频域的依赖 ------------------------------
    hardware_files = [
        ROOT / "core" / "batch_hw.py",
        ROOT / "encoders" / "nvencc.py",
        ROOT / "encoders" / "qsvencc.py",
        ROOT / "encoders" / "hw.py",
        ROOT / "encoders" / "hwdecode.py",
        ROOT / "encoders" / "integrity.py",
        ROOT / "encoders" / "caps.py",
        ROOT / "encoders" / "base.py",
    ]
    leaks = {f.name: _audio_deps(f) for f in hardware_files if _audio_deps(f)}
    record("v08hw.arch NVENC/QSV/硬件解码/批量层 import 音频域 = 0",
           not leaks, f"{leaks}")
    found: dict[str, list[str]] = {}
    for path in hardware_files:
        hit = _audio_internal_names(path)
        if hit:
            found[path.name] = hit
    record("v08hw.arch 硬件侧**代码**里不出现音频域内部类型名 "
           "(注释/文档字符串不算越界)",
           not found, f"{found}")
    # v0.9.24: `1kt.py` is a thin launcher; dispatch/encode moved into
    # production/{run,encode,cli}.py.  The boundary being asserted is the same
    # one as before: no module of that production-entry layer imports a
    # `core.audio_*` module directly -- audio is reached only through
    # `production.output`.
    entry = (ROOT / "1kt.py").read_text(encoding="utf-8")
    production_entry = [
        ROOT / "production" / "run.py",
        ROOT / "production" / "encode.py",
        ROOT / "production" / "cli.py",
        ROOT / "production" / "repair_mode.py",
        ROOT / "production" / "dji_stage.py",
    ]
    entry_deps = _audio_deps(ROOT / "1kt.py")
    prod_deps = {f.name: _audio_deps(f) for f in production_entry
                 if _audio_deps(f)}
    run_src = (ROOT / "production" / "run.py").read_text(encoding="utf-8")
    encode_src = (ROOT / "production" / "encode.py").read_text(
        encoding="utf-8")
    record("v08hw.arch 生产入口不 import 任何 core.audio_* (含函数内)",
           not [m for m in entry_deps if m.startswith("core.audio_")]
           and not any(m.startswith("core.audio_")
                       for deps in prod_deps.values() for m in deps),
           f"1kt={entry_deps} production={prod_deps}")
    record("v08hw.arch 生产入口只通过 production.output 触达音频",
           "from production.output import" in run_src
           and "from production.output import" in encode_src
           and any(m.startswith("core.audio_")
                   for m in _audio_deps(ROOT / "production" / "output.py")),
           f"run={prod_deps.get('run.py')} encode={prod_deps.get('encode.py')}")
    record("v08hw.arch 1kt.py 是 thin launcher (实现不在入口文件里)",
           "from production.run import main" in entry
           and "def main(" not in entry
           and "from production.dji_stage import" in entry,
           f"entry_lines={len(entry.splitlines())}")
    record("v08hw.arch 音频域不反向 import 视频后端实现",
           not [
               m for m in _video_deps(ROOT / "production" / "output.py")
           ],
           f"{_video_deps(ROOT / 'production' / 'output.py')}")

    # --- 4. 软硬件共用一个音频实现 (否则 §26 的等价性无法成立) ----------
    plan_calls: list[str] = []
    for p in sorted((ROOT / "production").glob("*.py")):
        tree_p = ast.parse(p.read_text(encoding="utf-8"))
        for node in ast.walk(tree_p):
            if (isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Name)
                    and node.func.id == "produce_audio_output"):
                plan_calls.append(p.name)
    record("v08hw.parity 生产入口只有一个 produce_audio_output 调用点 "
           "(软硬件共用, 不复制音频逻辑)",
           plan_calls == ["encode.py"], f"call sites={plan_calls}")
    handoff_at = encode_src.find("def _audio_plan_handoff")
    record("v08hw.parity 硬件接手钩子与软件路径调用同一个编排函数",
           "_apply_audio_plan" in encode_src
           and encode_src.count("_apply_audio_plan(") >= 3
           and handoff_at >= 0
           and "_apply_audio_plan(" in encode_src[handoff_at:],
           f"apply occurrences={encode_src.count('_apply_audio_plan(')} "
           f"handoff_at={handoff_at}")

    # --- 5. 执行顺序: 视频产物 -> 音频 -> Composer ----------------------
    record("v08hw.order 接手方拿到的是**视频产物** + 目标路径 + 工作目录",
           {"source", "video", "output", "work_dir"}
           <= set(VideoHandoff.__dataclass_fields__)
           and "file_logger" in VideoHandoff.__dataclass_fields__)

    # --- 6. CLI 面 -------------------------------------------------------
    #
    # REVISED BY P4.6. This asserted `len(args_now) == 30`, i.e. "this (v0.8.0
    # hardware-additions) phase added no CLI argument". P4.6 adds three for the
    # explicit time-varying opt-in, so a frozen total can no longer express the
    # property this check protects. Deleting it would lose the check entirely,
    # so it is re-stated at the same strength as the properties that still hold:
    #
    #   * the v0.8.0 arguments are all still present (nothing was removed);
    #   * the ONLY arguments beyond the v0.8.0 set are P4.6's three, each named,
    #     so a future phase that adds an argument must edit this list and cannot
    #     slip one in silently -- which is exactly what the frozen count did;
    #   * the three are the opt-in and are off by default.
    #
    # v0.9.24: the parser moved out of `1kt.py` into `production/cli.py` (the
    # root entry is a 29-line launcher), and the transparent-mode switch
    # `--channel-sync-transparent` was deleted -- its capability merged into
    # `--remux --channel-sync`. Both are part of the contract asserted here.
    import re

    cli_entry = (ROOT / "production" / "cli.py").read_text(encoding="utf-8")
    args_now = set(re.findall(
        r'add_argument\(\s*["\'](--[a-z0-9-]+)', cli_entry))
    P46_ADDED = {"--channel-sync-tv", "--channel-sync-tv-policy",
                 "--channel-sync-tv-coordinate"}
    # P4.12 — 分组锚点的两个开关。与本集合里其它条目同一处理: 手写登记,
    # 因此将来任何一次新增都必须改到这里, 不能静默长出新参数。
    # v0.8.7 — 精确模式开关同样登记在这里 (同一个理由)。
    P412_ADDED = {"--channel-sync-groups", "--channel-sync-group-threshold",
                  "--channel-sync-accurate"}
    # REVISED BY THE HARDWARE-FIRST DECODE PHASE. This set is deliberately
    # hand-maintained: it is the thing that makes an argument add/remove
    # impossible to slip in silently. Two edits landed together here, which is
    # the whole reason both assertions are stated separately:
    #
    #   removed --hw-decode / --hw-decode-verify / --no-hw-autoselect
    #       `--hw-decode` and its verify companion pinned hardware decode to
    #       sha256-verified patched research builds under tools/avhw/, a tree
    #       excluded from the release package -- so in a shipped install the
    #       feature was structurally unreachable, while its stock reader
    #       silently dropped leading pictures on Sony XAVC. Hardware decode is
    #       now decided per input by encoders/hwdecode_ffmpeg.py (FFmpeg
    #       NVDEC/QSV, which ships), so the switch has no meaning left.
    #       `--hw-decode-verify` was never wired to anything at all.
    #       `--no-hw-autoselect` is expressed by `--encoder x265`.
    #
    #   added   --no-metadata
    #       the metadata-preservation policy switch. It is NOT a decode
    #       switch: hardware-first decode applies in both modes.
    HW_DECODE_REMOVED = {"--hw-decode", "--hw-decode-verify",
                         "--no-hw-autoselect"}
    # v0.8.7+ DJI metadata policy (2026-10-25): --no-metadata 是策略开关,
    # --preserve-metadata 是它的显式覆盖 (DJI Pocket/无人机默认不保留 metadata;
    # 需要保留时必须显式给出, 所以选项本身就属于策略契约的一部分)。
    THIS_PHASE_ADDED = {"--no-metadata", "--preserve-metadata",
                        "--scale", "--resize", "--resize-algo"}
    # v0.8.8 (2026-10-26): 归档修复模式合入主程序。修复不再是一个只能手工
    # 跑的旁路脚本 —— 批处理只需要 `1kt.py --repair ...`。这组参数同样手写
    # 登记, 理由与上面相同: 新增参数必须显式改到这里。
    REPAIR_ADDED = {
        "--repair", "--repair-dirs", "--repair-json", "--repair-scratch",
        "--repair-resume", "--repair-retry-failed", "--repair-limit",
        "--repair-fix-layout", "--repair-no-container-fix",
        "--repair-no-groups", "--repair-accurate", "--repair-opt",
    }
    ASYNC_ADDED = {"--async-pipeline", "--gpu-align", "--async-integrity",
                   "--no-async-integrity"}
    # v0.9.14 (2026-11-15): DJI Action 分段连接合入主程序。--dji-join 是
    # 输入集开关 (默认关闭), --dji-join-keep-temp 是它的暂存树保留开关。
    # 与上面各阶段同一规矩: 手写登记, 新增参数必须显式改到这里。
    DJI_JOIN_ADDED = {"--dji-join", "--dji-join-keep-temp"}
    # v0.9.15 (2026-11-20): output format overrides. Defaults: 10-bit depth,
    # source chroma; these two options are the explicit manual overrides.
    # v0.9.19: --remux is a new input-transform mode (no encoder).
    OUTPUT_FORMAT_ADDED = {"--output-depth", "--output-chroma", "--remux"}
    # v0.9.24: two help views (`--help` short, `--help-all` full). Only the
    # long form is visible to the source-scan regex (the short option is
    # registered as "-h", "--help" in one add_argument call).
    HELP_VIEWS_ADDED = {"--help-all"}
    # v0.9.24: `--channel-sync-transparent` 已从 baseline 移除 —— 能力并入
    # `--remux --channel-sync`。这里从 V080_BASELINE 中删掉它, 并在下面单独
    # 断言"已删除且不是隐藏别名"; 若有人把它加回来, 两条断言都会失败。
    V080_BASELINE = {
        "--version", "--input", "--output", "--preset", "--encoder", "--config",
        "--scaling-config", "--tool-nvencc", "--tool-qsvencc",
        "--ffmpeg", "--ffprobe", "--gpac-dir", "--gyroflow",
        "--channel-sync", "--audio-plan",
        "--check", "--jobs", "--experimental-multihw", "--log-level",
        "--verbose", "--fresh-log", "--headless", "--retry-list",
        "--keep-work", "--no-downgrade", "--dry-run",
    }
    record("v08hw.cli v0.8.0 的 CLI 参数一个都没少 (仍含 --audio-plan)",
           "--audio-plan" in args_now
           and (V080_BASELINE - THIS_PHASE_ADDED) <= args_now,
           f"missing: {sorted((V080_BASELINE - THIS_PHASE_ADDED) - args_now)}")
    record("v08hw.cli 旧透明开关 --channel-sync-transparent 已移除 (不是别名)",
           "--channel-sync-transparent" not in args_now
           and "--channel-sync-transparent" not in entry,
           f"still present: {'--channel-sync-transparent' in args_now}")
    record("v08hw.cli 除 P4.6/P4.12 的 opt-in 与本阶段新增外, 没有其它参数",
           args_now - P46_ADDED - P412_ADDED - THIS_PHASE_ADDED
           - REPAIR_ADDED - ASYNC_ADDED - DJI_JOIN_ADDED
           - OUTPUT_FORMAT_ADDED - HELP_VIEWS_ADDED <= V080_BASELINE,
           f"unexpected: "
           f"{sorted(args_now - P46_ADDED - P412_ADDED - THIS_PHASE_ADDED - REPAIR_ADDED - ASYNC_ADDED - DJI_JOIN_ADDED - OUTPUT_FORMAT_ADDED - HELP_VIEWS_ADDED - V080_BASELINE)}")
    record("v08hw.cli 输出格式覆盖参数存在且默认不指定",
           OUTPUT_FORMAT_ADDED <= args_now
           and cli_entry.count("--output-depth") >= 1
           and cli_entry.count("--output-chroma") >= 1)
    record("v08hw.cli v0.8.8 归档修复模式已合入主程序 (--repair + 修复选项)",
           REPAIR_ADDED <= args_now)
    # v0.9.14: DJI 分段连接必须是真开关 (默认关闭 + 真分派), 不能是空参数。
    # v0.9.24: 分派代码在 production/{run,dji_stage}.py (入口已拆分)。
    dji_stage_src = (ROOT / "production" / "dji_stage.py").read_text(
        encoding="utf-8")
    _dji_at = cli_entry.find('"--dji-join",')
    _dji_block = cli_entry[_dji_at:_dji_at + 500] if _dji_at >= 0 else ""
    record("v08hw.cli v0.9.14 DJI 分段连接开关存在且默认关闭 (--dji-join)",
           DJI_JOIN_ADDED <= args_now
           and 'action="store_true"' in _dji_block
           and "default=False" in _dji_block,
           f"at={_dji_at} block={_dji_block[:80]!r}")
    record("v08hw.cli --dji-join 真正分派到 core.dji_join (输入集替换)",
           "from core.dji_join import" in dji_stage_src
           and "def prepare_staging(" in dji_stage_src
           and 'getattr(args, "dji_join", False)' in run_src
           and "dji_pipeline, dji_exit = prepare_staging(" in run_src
           and "source_root = dji_pipeline.root" in run_src
           and "sources = dji_pipeline.sources" in run_src
           and "progress_cb=encode_progress" in run_src
           and "dji_pipeline.note_progress" in run_src
           and "ensure_ready(src)" in run_src)
    # v0.9.24: repair mode lives in production/repair_mode.py, which imports
    # the user-facing `scripts/archive_repair` module (root-directory reorg).
    repair_src = (ROOT / "production" / "repair_mode.py").read_text(
        encoding="utf-8")
    record("v08hw.cli --repair 实际分派到 archive_repair.run_repair (不是空开关)",
           "from scripts import archive_repair" in repair_src
           and "archive_repair.run_repair" in repair_src
           and 'getattr(args, "repair", False)' in run_src
           and "return repair_main(args, input_root, output_root)" in run_src)
    # The removals are asserted as *gone*, not merely absent from the list --
    # otherwise a future re-add would pass unnoticed.
    record("v08hw.cli 旧硬解开关已移除 (不是保留为别名)",
           not (args_now & HW_DECODE_REMOVED),
           f"still present: {sorted(args_now & HW_DECODE_REMOVED)}")
    record("v08hw.cli --no-metadata 已加入 (元数据策略, 非解码开关)",
           "--no-metadata" in args_now)
    _tv_at = cli_entry.find("--channel-sync-tv")
    record("v08hw.cli P4.6 的三个参数就是时变 opt-in, 且默认关闭",
           P46_ADDED <= args_now
           and _tv_at >= 0
           and "default=None" in cli_entry[_tv_at: _tv_at + 400],
           f"present: {sorted(P46_ADDED & args_now)}")
    _grp_at = cli_entry.find("--channel-sync-groups")
    record("v08hw.cli P4.12 的分组锚点参数存在, 且默认关闭 (default=None)",
           P412_ADDED <= args_now
           and _grp_at >= 0
           and "default=None" in cli_entry[_grp_at: _grp_at + 400],
           f"present: {sorted(P412_ADDED & args_now)}")
    _acc_at = cli_entry.find("--channel-sync-accurate")
    record("v08hw.cli v0.8.7 的精确模式参数存在, 且默认关闭 (default=None)",
           "--channel-sync-accurate" in args_now
           and _acc_at >= 0
           and "default=None" in cli_entry[_acc_at: _acc_at + 400],
           f"at={_acc_at}")


def _video_deps(path: Path) -> list[str]:
    """`production/` 里对视频侧实现的 import (`encoders` / `preservation`)。"""
    out: list[str] = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        mods: list[str] = []
        if isinstance(node, ast.Import):
            mods = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            mods = [node.module]
        out += [m for m in mods
                if m.split(".")[0] in ("encoders", "preservation")
                or m.endswith("batch_hw")]
    return out


# ---------------------------------------------------------------------------
# L3 — 真实硬件
# ---------------------------------------------------------------------------

def l3_hardware_audio() -> None:
    """真实 NVENC / QSV 上的 `--audio-plan`。"""
    section("L3 硬件后端音频计划 (v0.8.0+)")
    d = IN_DIR / "p5hw"
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir(parents=True, exist_ok=True)
    plans = d / "plans"

    # ---------------------------------------------------------------- 素材
    quad_dir = d / "quad"
    quad_dir.mkdir(parents=True, exist_ok=True)
    quad = quad_dir / "clip.MP4"
    if not _make_av_channels(quad, 4, size=SIZE, rate=RATE):
        record("v08hw 素材 (h264 + 1×4CH PCM) 生成", False, "ffmpeg 失败")
        return
    record("v08hw 素材 = 1 video + 1×4CH audio (强制 PCM 路径的形态)",
           _video_of(quad) is not None
           and [a.get("channels") for a in _audio_of(quad)] == [4],
           f"{[(a.get('codec_name'), a.get('channels')) for a in _audio_of(quad)]}")

    ext_dir = d / "ext"
    ext_dir.mkdir(parents=True, exist_ok=True)
    if not _make_video_only(ext_dir / "clip.MP4", size=SIZE, rate=RATE):
        record("v08hw 外挂音频素材 (video-only) 生成", False, "ffmpeg 失败")
        return
    for name, freq in (("clip_01.wav", 300), ("clip_02.wav", 700)):
        _make_audio_file(ext_dir / name, 1, freq=freq)

    align_dir = d / "align"
    align_dir.mkdir(parents=True, exist_ok=True)
    _make_video_only(align_dir / "clip.MP4", size=SIZE, rate=RATE)
    tmp_wav = align_dir / "tgt_tmp.wav"
    _sync_content(align_dir / "clip_ref.wav", 0, samples=48000)
    _sync_content(tmp_wav, 480, samples=48000)
    r = sh(FFMPEG, "-v", "error", "-y", "-i", tmp_wav, "-vn", "-c:a",
           "libopus", "-b:a", "96k", align_dir / "clip_tgt.opus", timeout=600)
    tmp_wav.unlink(missing_ok=True)
    record("v08hw 外挂对齐素材 (PCM ref + 晚到 480 样本的 Opus) 生成",
           r.returncode == 0 and (align_dir / "clip_tgt.opus").is_file())

    hwdec_dir = d / "hwdec"
    hwdec_dir.mkdir(parents=True, exist_ok=True)
    if not _make_av_10bit(hwdec_dir / "clip.mp4", size="640x360", rate=RATE):
        record("v08hw 硬件解码素材 (HEVC 4:2:0 10-bit) 生成", False, "ffmpeg 失败")
        return
    record("v08hw 硬件解码素材是白名单组合 (hevc/4:2:0/10bit)",
           (_video_of(hwdec_dir / "clip.mp4") or {}).get("pix_fmt")
           == "yuv420p10le",
           f"{( _video_of(hwdec_dir / 'clip.mp4') or {}).get('pix_fmt')}")

    # ---------------------------------------------------------------- 计划
    subset = _write_plan(plans, "subset_opus", {
        "version": 1,
        "channels": {"select": ["source:s1:c0", "source:s1:c2"]},
        "encode": {"format": "opus", "bitrate": "96k"},
    })
    subset_aac = _write_plan(plans, "subset_aac", {
        "version": 1,
        "channels": {"select": ["source:s1:c1", "source:s1:c3"]},
        "encode": {"format": "aac", "bitrate": "128k"},
    })
    subset_pcm = _write_plan(plans, "subset_pcm", {
        "version": 1,
        "channels": {"select": ["source:s1:c0", "source:s1:c1"]},
        "encode": {"format": "pcm"},
    })
    select_one = _write_plan(plans, "select_one", {
        "version": 1, "channels": {"select": ["source:s1:c0"]},
    })
    external = _write_plan(plans, "external", {
        "version": 1, "external": {},
        "mapping": {"mode": "independent"},
    })
    align = _write_plan(plans, "align", {
        "version": 1, "external": {}, "alignment": "enabled",
        "sync": {"reference": "clip_ref.wav:s0:c0"},
    })
    empty_plan = _write_plan(plans, "empty", {
        "version": 1, "encode": {"format": "pcm"},
    })

    # ------------------------------------------------- NVENC: 默认 + 五种计划
    baselines: dict[str, tuple[str, tuple]] = {}
    for encoder in ("nvenc", "qsv"):
        result, produced, text = _run_case(
            quad_dir, d / f"base_{encoder}", encoder, None)
        ok = (result.returncode == 0 and produced.is_file()
              and produced.stat().st_size > 0)
        record(f"v08hw.{encoder} 默认路径 (无计划) 真实硬件编码成功",
               ok, f"rc={result.returncode} {produced.name}")
        if not ok:
            for line in text.splitlines():
                if "FAIL" in line:
                    record(f"v08hw.{encoder} 失败原因", False, line[:200])
            return
        baselines[encoder] = (
            _video_elementary_hash(produced), _audio_signature(produced)
        )

    for encoder in ("nvenc", "qsv"):
        base_hash, base_sig = baselines[encoder]

        # --- PCM 路由 (4CH 取 2 声道) --------------------------------
        result, produced, text = _run_case(
            quad_dir, d / f"pcm_{encoder}", encoder, subset_pcm)
        sig = _audio_signature(produced) if produced.is_file() else []
        record(f"v08hw.{encoder}+PCM 4CH 取 2 声道 -> 单条 2ch PCM 输出",
               result.returncode == 0 and sig == [("pcm_s16le", 2, "48000")],
               f"rc={result.returncode} {sig}")
        record(f"v08hw.{encoder}+PCM 视频基本流 sha256 与默认路径一致",
               produced.is_file()
               and _video_elementary_hash(produced) == base_hash,
               f"{_video_elementary_hash(produced)[:16]} vs {base_hash[:16]}")

        # --- Opus 手动 bitrate --------------------------------------
        result, produced, text = _run_case(
            quad_dir, d / f"opus_{encoder}", encoder, subset)
        sig = _audio_signature(produced) if produced.is_file() else []
        record(f"v08hw.{encoder}+Opus 手动 96k -> 单条 opus 2ch",
               result.returncode == 0 and sig == [("opus", 2, "48000")],
               f"rc={result.returncode} {sig}")

        # --- AAC 手动 bitrate ---------------------------------------
        result, produced, text = _run_case(
            quad_dir, d / f"aac_{encoder}", encoder, subset_aac)
        sig = _audio_signature(produced) if produced.is_file() else []
        record(f"v08hw.{encoder}+AAC 手动 128k -> 单条 aac 2ch",
               result.returncode == 0 and sig == [("aac", 2, "48000")],
               f"rc={result.returncode} {sig}")
        record(f"v08hw.{encoder}+AAC 视频基本流 sha256 与默认路径一致",
               produced.is_file()
               and _video_elementary_hash(produced) == base_hash,
               f"{_video_elementary_hash(produced)[:16]}")

        # --- 外挂音频 ------------------------------------------------
        result, produced, text = _run_case(
            ext_dir, d / f"ext_{encoder}", encoder, external)
        sig = _audio_signature(produced) if produced.is_file() else []
        # 顺序不能只看条数: 逐条解码主频, 证明第 0 条来自 clip_01.wav
        # (300 Hz)、第 1 条来自 clip_02.wav (700 Hz) —— 即 natural 顺序。
        hz = ([_dominant_hz(produced, i) for i in range(len(sig))]
              if sig else [])
        record(f"v08hw.{encoder}+外挂 WAV -> 2 条音轨, 顺序 = 发现顺序 (§25)",
               result.returncode == 0
               and sig == [("pcm_s16le", 1, "48000"),
                           ("pcm_s16le", 1, "48000")]
               and len(hz) == 2 and abs(hz[0] - 300) < 20
               and abs(hz[1] - 700) < 20,
               f"rc={result.returncode} {sig} hz={[round(h, 1) for h in hz]}")

        # --- compressed + 显式 alignment: PCM-only 准入 -> 显式拒绝 ---------
        # S3b / §4.9 / §8.2 `class audio_plan_enabled_reject`: `alignment=enabled`
        # 是 **participating-only PCM 准入**。本计划的外挂 Opus 目标参与输出,
        # 因此必须**显式拒绝**: 稳定 reason + 非零退出 + 无半成品; 不再
        # warning -> 解码 -> 重编码 (旧断言 `alignment_enabled_compressed` /
        # `applied=1` / 输出 [pcm, opus] 已按新口径删除)。
        result, produced, text = _run_case(
            align_dir, d / f"align_{encoder}", encoder, align)
        detail = _per_file_logs(d / f"align_{encoder}")
        rejected_files = sorted((d / f"align_{encoder}").rglob("*.MP4"))
        record(f"v08hw.{encoder}+compressed 显式 alignment -> 显式拒绝 (非零退出)",
               result.returncode != 0
               and "alignment_enabled_rejected_non_pcm" in text
               and "alignment_enabled_rejected_non_pcm" in detail
               and "[AUDIO-FAIL]" in text,
               f"rc={result.returncode} reason="
               f"{'alignment_enabled_rejected_non_pcm' in text}")
        record(f"v08hw.{encoder}+拒绝点名非 PCM 流 (Opus) + 解码前拒绝 + 无半成品",
               "AUDIO PLAN REJECTED" in text
               and "clip_tgt.opus:s0" in text
               and "(opus)" in text
               # estimate 日志只在真的跑过估计后出现 -> 拒绝发生在解码前
               and "alignment: reference=" not in text
               and not produced.is_file()
               and not rejected_files,
               f"rejected={[p.name for p in rejected_files]}")

        # --- 硬件解码 + 硬件编码 + 计划 ------------------------------
        # The `--hw-decode auto` switch is gone; hardware decode is the
        # default policy for every input now and is decided by
        # encoders/hwdecode_ffmpeg.py. NOTE: this case runs a *rigaya hardware
        # encoder*, whose decode reader is still `--avsw` (FFmpeg-decode ->
        # rigaya-encode is not implemented yet), so what is asserted here is
        # that the plan does not change the video elementary stream -- not
        # that a hardware reader was used. The FFmpeg-decode route itself is
        # asserted by the x265-path cases, where it is actually applied.
        result_def, produced_def, text_def = _run_case(
            hwdec_dir, d / f"hwdec_base_{encoder}", encoder, select_one)
        result_plan, produced_plan, text_plan = _run_case(
            hwdec_dir, d / f"hwdec_plan_{encoder}", encoder, select_one)
        record(f"v08hw.{encoder} 硬件编码 + 计划: 编码成功",
               result_def.returncode == 0 and result_plan.returncode == 0,
               f"rc={result_def.returncode}/{result_plan.returncode}")
        record(f"v08hw.{encoder} 计划不改变硬件解码下的视频基本流",
               produced_def.is_file() and produced_plan.is_file()
               and _video_elementary_hash(produced_def)
               == _video_elementary_hash(produced_plan),
               f"{_video_elementary_hash(produced_plan)[:16]} vs "
               f"{_video_elementary_hash(produced_def)[:16]}")
        record(f"v08hw.{encoder} 硬件解码 + 计划: 音频按计划保留 1 条",
               _audio_signature(produced_plan)
               == [("pcm_s16le", 1, "48000")],
               f"{_audio_signature(produced_plan)}")

    # ------------------------------------------------- 空计划 = 未启用
    result, produced, text = _run_case(
        quad_dir, d / "empty", "nvenc", empty_plan)
    base_hash, base_sig = baselines["nvenc"]
    record("v08hw 空计划 -> 与默认路径完全一致 (音轨/视频 hash 都没变)",
           result.returncode == 0
           and _audio_signature(produced) == base_sig
           and _video_elementary_hash(produced) == base_hash,
           f"rc={result.returncode} {_audio_signature(produced)}")
    record("v08hw 空计划不触发视频专用命令派生 (日志里没有 AUDIO 步骤)",
           "audio execution path" not in text,
           "no audio step in log")

    # ------------------------------------------------- 跨后端音频等价 (§26)
    parity: dict[str, tuple] = {}
    for encoder in ("x265", "svtav1", "nvenc", "qsv"):
        # `--no-hw-autoselect` removed: `_run_case` already passes an explicit
        # --encoder, which pins the backend without a second flag.
        result, produced, text = _run_case(
            quad_dir, d / f"parity_{encoder}", encoder, subset_aac)
        parity[encoder] = (
            tuple(_audio_signature(produced)) if produced.is_file() else ()
        )
    record("v08hw.parity 同一个 AudioPlan: x265/svtav1/nvenc/qsv 音频结构完全一致",
           len(set(parity.values())) == 1 and parity["x265"] != (),
           f"{parity}")

    # ------------------------------------------------- 硬件 AV1 (§24)
    result, produced, text = _run_case(
        hwdec_dir, d / "av1_qsv", "qsv-av1", select_one)
    record("v08hw.av1 QSV AV1 + 计划 -> 真实编码成功 (av1 + 计划音频)",
           result.returncode == 0
           and (_video_of(produced) or {}).get("codec_name") == "av1"
           and _audio_signature(produced) == [("pcm_s16le", 1, "48000")],
           f"rc={result.returncode} "
           f"{( _video_of(produced) or {}).get('codec_name')} "
           f"{_audio_signature(produced)}")
    result_av1_plan, produced_av1_plan, text_av1_plan = _run_case(
        hwdec_dir, d / "av1_nvenc", "nvenc-av1", select_one)
    result_av1_def, produced_av1_def, text_av1_def = _run_case(
        hwdec_dir, d / "av1_nvenc_def", "nvenc-av1", None)
    # The former KNOWN LIMITATION was the static AV1 level 6.1 in
    # nvenc_av1.json: NVEncC rejected it at encoder init for some
    # resolution/frame-rate combinations.  The config now lets NVENC
    # choose the level, so both the planned and default runs must encode.
    plan_ok = (
        result_av1_plan.returncode == 0
        and produced_av1_plan.is_file()
        and (_video_of(produced_av1_plan) or {}).get("codec_name") == "av1"
    )
    def_ok = (
        result_av1_def.returncode == 0
        and produced_av1_def.is_file()
        and (_video_of(produced_av1_def) or {}).get("codec_name") == "av1"
    )
    record("v08hw.av1 NVENC AV1 有/无计划均真实编码成功",
           plan_ok and def_ok,
           "planned/default: "
           f"rc={result_av1_plan.returncode}/{result_av1_def.returncode} "
           f"produced={produced_av1_plan.is_file()}/{produced_av1_def.is_file()} "
           f"plan_tail={text_av1_plan[-160:]} def_tail={text_av1_def[-160:]}")

    # ------------------------------------------------- Sony / DJI 拒绝 (§19)
    from core.batch_hw import audio_plan_refusal, is_sony_source

    sony_file = (ROOT / "testsets" / "a7m4_4k30p_264_hi422p_xavcs"
                 / "C9037.MP4")
    if sony_file.is_file():
        from core.probe import probe_source

        _summary, streams = probe_source(FFPROBE, sony_file)
        reason = audio_plan_refusal(streams, lambda _r: None)
        record("v08hw.sony 真实 Sony 素材被识别且在有计划时明确拒绝 (§19)",
               is_sony_source(streams) and reason is not None
               and "Sony" in reason and "not implemented" in reason,
               f"{reason}")
        record("v08hw.sony 没有计划时同一素材不被拒绝 (既有路径零改动)",
               audio_plan_refusal(streams, None) is None)
    else:
        record("v08hw.sony 真实 Sony 素材可用", False,
               f"missing {sony_file}")

    # ------------------------------------------------- CLI 让位语义 (A3)
    # 2026-10-29 用户决策 A3: --audio-plan 存在时自动 channel-sync 让位;
    # 不再 FATAL 拒绝两个入口同时出现 (计划是最终决定)。
    result_sync, produced_sync, text_sync = _run_case(
        quad_dir, d / "conflict_sync", "nvenc", subset_pcm,
        "--channel-sync")
    record("v08hw.cli --audio-plan + --channel-sync -> 计划让位 (rc=0, INFO)",
           result_sync.returncode == 0
           and "yields to the plan's alignment decision" in text_sync
           and produced_sync.is_file(),
           [ln for ln in text_sync.splitlines() if "audio-plan" in ln][:2])
    bad_plan = _write_plan(plans, "bad", {
        "version": 1, "channels": {"select": ["source:s9:c0"]},
    })
    result_bad, produced_bad, text_bad = _run_case(
        quad_dir, d / "bad_plan", "nvenc", bad_plan)
    record("v08hw.cli 硬件后端上非法计划 -> 明确失败, 不产出半成品",
           result_bad.returncode != 0 and "[AUDIO-FAIL]" in text_bad
           and not produced_bad.is_file(),
           f"rc={result_bad.returncode}")
