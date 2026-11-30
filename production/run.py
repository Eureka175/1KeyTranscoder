#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""批处理主流程 (从 1kt.py 拆出): 模式分发、编码调度、收尾。

入口 `1kt.py` 只调用本模块的 `main()`; 编码实现在 production/encode.py,
CLI 契约在 production/cli.py, 修复入口在 production/repair_mode.py,
DJI 连接编排在 production/dji_stage.py。
"""
from __future__ import annotations

import argparse
import contextlib
import json
import logging
import os
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from core.batch_hw import (
    BatchCtx,
    _meta_manifest,
    detect_vfr,
    hw_backend_for,
    is_dji_source,
    place_final,
    run_hw_pool,
    run_multihw_pool,
    load_retry_list,
    record_failure,
)
from core.config import (
    find_executable,
    load_config,
    load_json_file,
    load_scaling_config,
    load_svtav1_config,
    resolve_config_file,
    verify_executable,
)
from core.dashboard import DashboardStatus
from core.logging_utils import (
    SCALING_CSV_FIELDS,
    append_csv,
    build_file_logger,
    make_scaling_csv_row,
    resolve_log_level,
    setup_logger,
)
from core.models import PRESETS, EffectiveParams
from core.paths import (
    discover_sources,
    format_path_relation,
    job_id_for,
    output_path_for,
    per_file_log_path,
)
from core.postprobe import postprobe_and_log
from core.probe import build_source_info, count_frames, probe_source
from core.scaling import ScalingEngine
from core.source_classifier import SourceClassifier
from core.workdir import gc_job_dir
from core.remux import remux_main
from core.version import version_string
from encoders.svtav1 import SvtAv1Backend
from encoders.x265 import X265Backend
from encoders.format_policy import (
    configure_output_format,
    plan_output_format,
)
from encoders.resize import (
    DEFAULT_RESIZE_ALGO,
    RESIZE_ALGOS,
    ResizeRequest,
    ResizeSpec,
    ScaleFactor,
    parse_resize_size,
    parse_scale_factor,
    resolve_resize,
)
from preservation.gpac import GpacContainerBackend
from preservation.gyroflow import find_gyroflow
from preservation.pipeline import run_sony_pipeline
from preservation.policy import log_metadata_plan, resolve_metadata_plan

EXPERIMENTAL_BANNER = (
    "=" * 72
    + "\n[EXPERIMENTAL] --experimental-multihw 已启用:\n"
    + "  多硬件后端并行属于实验性功能, 无法保证视频编码质量一致性.\n"
    + "  如需质量一致性保证, 请使用单后端模式 (默认).\n"
    + "=" * 72
)

#: `--audio-plan` 里选择器使用的**来源身份**。取固定名而不是文件名主干,
#: 这样同一份计划文件对整批素材都可读、可复现 ("source:s1:c0")。
AUDIO_SOURCE_ID = "source"


from core.autoselect import (
    AUTOSELECT_ORDER,
    HW_AUTOSELECT_FALLBACK,
    hw_encoders_available,
    resolve_default_backend,
)
from core.dashboard import spawn_dashboard
from production.cli import parse_args, _build_channel_sync_opts, _repair_jobs
from production.dji_stage import (
    cleanup_staging,
    mark_staging,
    prepare_staging,
    release_staging,
)
from production.encode import (
    AUDIO_SOURCE_ID,
    EXPERIMENTAL_BANNER,
    Prepared,
    _apply_audio_plan,
    _audio_plan_handoff,
    encode_one,
    encode_one_dji_x265,
    encode_one_sony,
    log_encode_header,
    prepare_source,
    run_ffmpeg,
)
from production.repair_mode import job_scratch, repair_main


def main() -> int:
    args = parse_args()
    # Output format policy is process-wide: default 10-bit depth, source
    # chroma; --output-depth/--output-chroma are explicit manual overrides.
    configure_output_format(
        depth=getattr(args, "output_depth", None),
        chroma=getattr(args, "output_chroma", None),
    )
    # CUDA audio alignment is enabled by default in fp32; an explicit
    # --gpu-align or KTS_GPU_ALIGN override wins.  The env var is the single
    # source of truth so long_take/measure_window_delays see the same mode in
    # worker threads.
    _cli_gpu = getattr(args, "gpu_align", None)
    _env_gpu = os.environ.get("KTS_GPU_ALIGN")
    _gpu_mode = _cli_gpu or _env_gpu or "fp32"
    _gpu_mode = str(_gpu_mode).strip().lower()
    if _gpu_mode in ("off", "0", "false", "no"):
        os.environ["KTS_GPU_ALIGN"] = "0"
    elif _gpu_mode == "fp64":
        os.environ["KTS_GPU_ALIGN"] = "fp64"
    else:
        os.environ["KTS_GPU_ALIGN"] = "fp32"

    # repo root (one level above production/), not the module directory
    script_dir = Path(__file__).resolve().parents[1]
    input_root = Path(args.input).resolve()
    output_root = Path(args.output).resolve()

    if not input_root.is_dir():
        print(f"[FATAL] input directory not found: {input_root}",
              file=sys.stderr)
        return 2
    if output_root == input_root or format_path_relation(
        output_root, input_root
    ):
        print("[FATAL] output directory must not be inside input directory.",
              file=sys.stderr)
        return 2

    # Hardware resize is explicit.  Parse it before any mode split so an
    # invalid shape can never reach an encoder.
    resize_request: ResizeRequest | None = None
    resize_value = getattr(args, "resize", None)
    scale_value = getattr(args, "scale", None)
    resize_algo = str(getattr(args, "resize_algo", DEFAULT_RESIZE_ALGO))
    if resize_value is not None:
        try:
            rw, rh = parse_resize_size(str(resize_value))
        except ValueError as exc:
            print(f"[FATAL] --resize: {exc}", file=sys.stderr)
            return 2
        resize_request = ResizeSpec(rw, rh, resize_algo)
    elif scale_value is not None:
        try:
            factor = parse_scale_factor(str(scale_value))
        except ValueError as exc:
            print(f"[FATAL] --scale: {exc}", file=sys.stderr)
            return 2
        resize_request = ScaleFactor(factor, resize_algo)

    if resize_request is not None:
        if getattr(args, "repair", False):
            print("[FATAL] --resize/--scale is not supported in --repair mode.",
                  file=sys.stderr)
            return 2
        if getattr(args, "remux", False):
            print("[FATAL] --resize/--scale is not supported in --remux mode.",
                  file=sys.stderr)
            return 2

    # --remux cannot run before the mode dispatch of repair.
    if getattr(args, "remux", False):
        if getattr(args, "repair", False):
            print("[FATAL] --remux cannot be combined with --repair.",
                  file=sys.stderr)
            return 2

    # --dji-join (默认关闭): DJI Action 分段连接后再走普通编码管线。
    # 它改变的是"输入集"而不是编码参数, 因此与几个自己拥有输入语义的
    # 模式互斥; 组合时明确拒绝, 不做"猜一个"的静默降级。
    if getattr(args, "dji_join", False):
        if getattr(args, "repair", False):
            print("[FATAL] --dji-join is not supported in --repair mode "
                  "(repair operates on already-produced archive files).",
                  file=sys.stderr)
            return 2
        if getattr(args, "retry_list", None):
            print("[FATAL] --dji-join cannot be combined with --retry-list: "
                  "the retry list names the original (still split) sources, "
                  "while --dji-join re-derives the input set.  Re-run without "
                  "--dji-join against the joined sources instead.",
                  file=sys.stderr)
            return 2
    elif getattr(args, "dji_join_keep_temp", False):
        print("[WARNING] --dji-join-keep-temp has no effect without "
              "--dji-join.", file=sys.stderr)
    if getattr(args, "async_integrity", False):
        if getattr(args, "experimental_multihw", False):
            print("[WARNING] --async-integrity is disabled with "
                  "--experimental-multihw (single-backend scheduler only).",
                  file=sys.stderr)

    # --repair: 归档成品修复模式 (与转码共用同一入口, 供批处理直接调用)。
    # 在解析编码器/工具链之前分流: 修复不需要编码器配置, 只需要
    # ffmpeg/ffprobe/GPAC, 由 archive_repair 自己解析。
    if getattr(args, "repair", False):
        return repair_main(args, input_root, output_root)

    # 通用工具链解析 (transparent 模式只需要 ffmpeg/ffprobe/GPAC)
    try:
        ffmpeg = find_executable("ffmpeg", script_dir, args.ffmpeg)
        ffprobe = find_executable("ffprobe", script_dir, args.ffprobe)
        verify_executable(ffmpeg, "ffmpeg")
        verify_executable(ffprobe, "ffprobe")
        gpac = GpacContainerBackend(
            Path(args.gpac_dir) if args.gpac_dir else None
        )
        gyroflow = find_gyroflow(
            Path(args.gyroflow) if args.gyroflow else None
        )
    except Exception as exc:
        print(f"[FATAL] {exc}", file=sys.stderr)
        return 2

    # --remux: lossless container rewrite (no encoder needed).  Sony files
    # use the XAVC remux path; with --dji-join, DJI split groups are joined
    # and their joined containers are rebuilt losslessly (no video encode).
    if getattr(args, "remux", False):
        incompatible = [
            ("--encoder", getattr(args, "encoder", None)),
            ("--retry-list", getattr(args, "retry_list", None)),
            ("--repair", getattr(args, "repair", False)),
            ("--audio-plan", getattr(args, "audio_plan", None)),
            ("--resize", getattr(args, "resize", None)),
            ("--scale", getattr(args, "scale", None)),
        ]
        for flag, value in incompatible:
            if value:
                print(f"[FATAL] --remux cannot be combined with {flag}.",
                      file=sys.stderr)
                return 2
        # --channel-sync is explicit opt-in for remux; groups/accurate/tv
        # imply it exactly like they do on the encode path.
        wants_sync = bool(
            getattr(args, "channel_sync", False)
            or getattr(args, "channel_sync_groups", None)
            or getattr(args, "channel_sync_accurate", None)
            or getattr(args, "channel_sync_tv", None)
        )
        channel_sync_opts = None
        if wants_sync:
            try:
                channel_sync_opts = _build_channel_sync_opts(args, script_dir)
            except Exception as exc:                # noqa: BLE001
                print(
                    f"[WARNING] channel-sync options: {exc} "
                    f"(production defaults used)", file=sys.stderr)
                from core.channel_sync import production_opts
                channel_sync_opts = production_opts(None)
        return remux_main(
            args=args,
            input_root=input_root,
            output_root=output_root,
            ffprobe=ffprobe,
            gpac=gpac,
            script_dir=script_dir,
            gyroflow=gyroflow,
            ffmpeg=ffmpeg,
            jobs=getattr(args, "jobs", "auto"),
            channel_sync=wants_sync,
            channel_sync_opts=channel_sync_opts,
        )

    try:
        default_config_name = {
            "x265": "x265.json",
            "svtav1": "svtav1.json",
            "nvenc": "nvenc.json",
            "qsv": "qsv.json",
            "nvenc-av1": "nvenc_av1.json",
            "qsv-av1": "qsv_av1.json",
        }
        if args.config:
            config_path = resolve_config_file(
                script_dir, args.config, "x265.json"
            )
            config = load_json_file(config_path)
            declared = str(config.get("encoder") or "x265").lower()
            if args.encoder and args.encoder != declared:
                raise ValueError(
                    f"--config declares encoder '{declared}' but "
                    f"--encoder {args.encoder} was given"
                )
            encoder_name = declared
        else:
            if args.encoder:
                encoder_name = args.encoder
            elif args.experimental_multihw:
                # multihw does its own probe of both backends a few lines
                # below; skip the default autoselect so --check-features
                # is not run twice (each probe costs seconds).
                encoder_name = "nvenc"
            else:
                # v0.6.2: default backend is capability-first
                # NVENC -> QSV -> x265 instead of the old fixed x265.
                print("Default backend autoselect (no --encoder given):")
                encoder_name = resolve_default_backend(args, script_dir)
                print(f"  -> {encoder_name}")
            config_path = resolve_config_file(
                script_dir, None, default_config_name[encoder_name]
            )
            config = load_json_file(config_path)

        profiles = config.get("profile")
        if not isinstance(profiles, dict) or any(
            p not in profiles for p in PRESETS
        ):
            raise ValueError(
                f"{config_path.name} must contain 'profile' with "
                f"{', '.join(PRESETS)}"
            )
        is_hardware = encoder_name in (
            "nvenc", "qsv", "nvenc-av1", "qsv-av1"
        )
        # --experimental-multihw owns hardware-backend selection: it probes,
        # ranks and schedules NVENC+QSV itself. Any explicit --encoder is a
        # conflict and is rejected up front -- including `nvenc`/`qsv`, which
        # previously acted as a silent "pin the primary backend" hint. A mode
        # that picks its own backends cannot also be told which to use, and a
        # hint that only sometimes wins is the kind of ambiguity that produces
        # a report whose stated backend is not the one that ran.
        multihw_backends: list[str] = []
        if args.experimental_multihw:
            if args.encoder:
                raise ValueError(
                    f"--experimental-multihw selects its own hardware "
                    f"encoders; --encoder {args.encoder} conflicts with it. "
                    f"Drop --encoder to let multihw probe and schedule the "
                    f"available hardware backends."
                )
            print("--experimental-multihw: probing hardware backends "
                  "(no --encoder required):")
            multihw_backends = hw_encoders_available(script_dir, print)
            if not multihw_backends:
                raise ValueError(
                    "no usable hardware encoder: --experimental-multihw "
                    "requires at least one usable HEVC hardware backend "
                    "(NVENC or QSV) and none was found. It does not fall back "
                    "to x265 by design. Run `1kt.py --check-features` to "
                    "inspect this machine."
                )
            if len(multihw_backends) == 1:
                print(f"  [WARN] only {multihw_backends[0]} is available — "
                      f"multihw degrades to a single-backend pool "
                      f"(quality-consistency caveat no longer applies)")
            # multihw owns the choice outright; no --encoder hint to honour.
            encoder_name = multihw_backends[0]
            is_hardware = True

        classifier = engine = scaling_config = scaling_path = None
        backend = None

        if encoder_name == "x265":
            config = load_config(config_path)
            scaling_path = resolve_config_file(
                script_dir, args.scaling_config, "x265_scaling.json"
            )
            scaling_config = load_scaling_config(scaling_path)
            classifier = SourceClassifier(scaling_config)
            engine = ScalingEngine(scaling_config)
            backend = X265Backend()
        elif encoder_name == "svtav1":
            config = load_svtav1_config(config_path)
            scaling_path = resolve_config_file(
                script_dir, args.scaling_config, "svtav1_scaling.json"
            )
            scaling_config = load_scaling_config(scaling_path)
            classifier = SourceClassifier(scaling_config)
            engine = ScalingEngine(scaling_config)
            backend = SvtAv1Backend()
    except Exception as exc:
        print(f"[FATAL] {exc}", file=sys.stderr)
        return 2

    output_root.mkdir(parents=True, exist_ok=True)
    logs_root = output_root / "logs"
    logs_root.mkdir(parents=True, exist_ok=True)

    total_log = logs_root / "total.log"
    preprobe_csv = logs_root / "preprobe.csv"
    preprobe_stream_csv = logs_root / "preprobe_streams.csv"
    postprobe_csv = logs_root / "postprobe.csv"
    postprobe_stream_csv = logs_root / "postprobe_streams.csv"
    scaling_csv = logs_root / "scaling.csv"
    preserve_reports = logs_root / "preserve_reports"
    failed_path = logs_root / "failed_files.json"

    quality_opts = (
        config.get("quality_check") if isinstance(config, dict) else None
    )
    # 生产工作点作为基线, config 文件的 channel_sync 块覆盖其上。
    # CLI 覆盖 (groups/accurate/tv*) 由 `_build_channel_sync_opts` 统一施加,
    # 与 `--remux --channel-sync` 共用同一份实现 (避免两个入口漂移)。
    channel_sync_opts = _build_channel_sync_opts(
        args, script_dir, config=config
    )
    # 2026-10-29 用户决策 A: 3–8 个 PCM 声道**默认自动对齐** (不再要求
    # --channel-sync)。入口只负责把 "是否调用 channel-sync" 传下去; 具体的
    # 参与集合判定 (声道数/混合 PCM+压缩/采样率) 全部由 `run_channel_sync`
    # 在解码前完成 —— 1kt.py 不写算法。`--channel-sync` 保留为兼容参数;
    # `--audio-plan` 存在时自动逻辑完全让位 (见下方 plan 解析处)。
    channel_sync_enabled = True

    # 显式音频计划 (v0.8.0+): 经典软件路径 (x265 / svtav1) 与硬件后端
    # (nvenc / qsv, 含 AV1) 都支持; Sony / DJI 保留管线有自己的音频处理方式,
    # 本阶段不去重构它们 —— 那些**文件**会被逐文件明确拒绝 (见 core/batch_hw),
    # 绝不"静默忽略用户显式给出的计划"。
    audio_plan_request = None
    if getattr(args, "audio_plan", None):
        from production.output import load_audio_plan_request

        try:
            audio_plan_request = load_audio_plan_request(args.audio_plan)
        except Exception as exc:                     # noqa: BLE001
            print(f"[FATAL] --audio-plan: {exc}", file=sys.stderr)
            return 2
        if channel_sync_enabled:
            # 2026-10-29 用户决策 A3: `--audio-plan` 存在时自动开启**完全
            # 让位** —— plan 的 alignment 才是最终决定; 不再 FATAL 拒绝两种
            # 入口同时出现 (用户显式给 --channel-sync 时按 plan 执行)。
            channel_sync_enabled = False
            print(
                "[INFO] --audio-plan present: automatic channel-sync "
                "auto-enable yields to the plan's alignment decision",
                file=sys.stderr,
            )
        if audio_plan_request.is_empty:
            # 只有编码格式、没有任何选择意图 -> 计划解析出来就是**默认计划**,
            # 执行图会是 NONE。此时直接当"未启用", 从而连"视频专用命令派生"
            # 都不会发生: 走的完全是既有路径, 零浪费。
            audio_plan_request = None

    work_root = output_root / ".1ktwork"
    logger = setup_logger(
        total_log,
        log_level=resolve_log_level(args.log_level),
        verbose=bool(args.verbose),
        fresh=bool(args.fresh_log),
    )
    logger.info("GPU audio alignment: %s", os.environ.get(
        "KTS_GPU_ALIGN", "fp32"))
    if audio_plan_request is not None and is_hardware:
        logger.warning(
            "[AUDIO] --audio-plan on a hardware backend: the video artifact "
            "is produced video-only and the audio is composed separately; "
            "Sony/DJI sources will be refused per file (not implemented on "
            "the preservation paths)"
        )

    if is_hardware:
        if args.experimental_multihw:
            print(EXPERIMENTAL_BANNER)
            if len(multihw_backends) >= 2:
                logger.warning(
                    "[EXPERIMENTAL] multihw enabled: quality consistency "
                    "NOT guaranteed"
                )
            else:
                # Degraded on purpose: only one hardware backend exists,
                # so cross-backend quality spread cannot occur.
                logger.warning(
                    "[WARNING] multihw requested but only %s is usable; "
                    "running a single-backend pool (experimental quality "
                    "caveat does not apply)",
                    multihw_backends[0] if multihw_backends else "none",
                )
            backend = hw_backend_for("nvenc", script_dir, args, work_root, logger)
            backend_qsv = hw_backend_for("qsv", script_dir, args, work_root, logger)
        else:
            backend = hw_backend_for(encoder_name, script_dir, args, work_root, logger)

        if resize_request is not None:
            for _candidate in (backend, locals().get("backend_qsv")):
                if _candidate is None:
                    continue
                if not getattr(_candidate, "supports_resize", False):
                    print(
                        f"[FATAL] --scale: {_candidate.name} build does not "
                        f"advertise --vpp-resize/--output-res; refusing to "
                        f"produce an unscaled file.", file=sys.stderr)
                    return 2

    # 环境版本记录 (软件 + 驱动) -> 结构化 JSON/CSV, 供行为复现
    try:
        from core.versions import collect_versions, write_version_report

        nvencc_path = None
        qsvencc_path = None
        if is_hardware:
            from core.config import find_hw_tool

            if encoder_name in ("nvenc", "nvenc-av1") or \
                    args.experimental_multihw:
                nvencc_path = find_hw_tool(script_dir, "NVEncC64.exe")
            if encoder_name in ("qsv", "qsv-av1") or \
                    args.experimental_multihw:
                qsvencc_path = find_hw_tool(script_dir, "QSVEncC64.exe")
        versions = collect_versions(
            ffmpeg=ffmpeg,
            ffprobe=ffprobe,
            gpac_version=gpac.version(),
            nvencc=nvencc_path,
            qsvencc=qsvencc_path,
            gyroflow=gyroflow,
            probe_svt=(encoder_name == "svtav1"),
            encoder=backend.name,
        )
        vj, vc = write_version_report(versions, logs_root)
        logger.info(
            "ENV VERSIONS | ffmpeg=%s | encoder=%s | %s",
            versions["tools"].get("ffmpeg", "?"),
            backend.name,
            "; ".join(
                f"{d['gpu']}={d['driver_version']}"
                for d in versions.get("gpu_drivers", [])
            )[:160],
        )
        logger.info("ENV REPORT | %s | %s", vj, vc)
    except Exception as exc:
        logger.warning("ENV VERSIONS FAILED | %s", exc)

    # ``--preset all`` was removed: it fanned one run out over every preset,
    # which multiplied output layout, retry-list semantics and (with multihw)
    # backend combinations by four. Running the CLI once per preset is
    # explicit and produces the same per-preset output paths, because each
    # single-preset run never inserts the <PRESET>/ level.
    requested = [args.preset.upper()]
    multiple_presets = len(requested) > 1        # always False; kept for the
    #                                              shared output-layout helper

    # --dji-join (default off): join the first DJI Action split group, hand
    # the staging tree to the ordinary pipeline, and let the stager produce
    # each following group while the previous one is being encoded.
    # Detection/joining lives in core.dji_join; this block only owns the
    # input-set substitution and the staging lifecycle.
    source_root = input_root
    dji_pipeline = None
    #: joined staging path -> join-time camera model tag (for META_POLICY logs)
    dji_preserve_sources: dict[Path, str | None] = {}
    if getattr(args, "dji_join", False):
        dji_pipeline, dji_exit = prepare_staging(
            args=args,
            input_root=input_root,
            output_root=output_root,
            ffprobe=ffprobe,
            gpac=gpac,
            # The logger already owns the console handler, so one call
            # reaches console + total.log without duplicated lines.
            log=lambda line: logger.info("%s", line),
        )
        if dji_exit is not None:
            return dji_exit
        if dji_pipeline is not None:
            source_root = dji_pipeline.root
            # Joined sources whose first segment was an Action-series camera:
            # the joined file has no movie `tool` tag any more, so the
            # preserve-by-default decision is carried explicitly (with the
            # join-time model, for the per-file META_POLICY log line).  The
            # stager adds each entry as that group's join completes.
            dji_preserve_sources = dji_pipeline.preserve_sources
            mark_staging(dji_pipeline)
            logger.info(
                "DJI-JOIN input substitution | %d group(s), progressive | "
                "staging=%s | preserve-by-default=%d | first group joined",
                len(dji_pipeline.groups), dji_pipeline.root,
                len(dji_preserve_sources),
            )
            if args.experimental_multihw:
                logger.warning(
                    "[DJI-JOIN] --experimental-multihw disabled for this run: "
                    "progressive joining requires one ordered backend pool"
                )

    if args.retry_list:
        retry_sources = load_retry_list(Path(args.retry_list))
        if not retry_sources:
            print(f"[FATAL] retry list empty or unreadable: {args.retry_list}",
                  file=sys.stderr)
            return 2
        sources = retry_sources
        logger.info("RETRY LIST | %d file(s) from %s",
                    len(sources), args.retry_list)
    elif dji_pipeline is not None:
        sources = dji_pipeline.sources
        logger.info(
            "DJI-JOIN staged inputs | %d file(s) | %d join group(s) staged "
            "on demand", len(sources), len(dji_pipeline.groups),
        )
    else:
        sources = discover_sources(input_root)

    jobs_value = args.jobs
    # Bounded and positive. The previous check accepted anything `int()` took,
    # so `--jobs 0` and `--jobs -3` silently meant single-threaded and
    # `--jobs 256` was handed straight to ThreadPoolExecutor. A concurrency
    # cap is a machine fact, not a preference: past it the work is oversubscribed
    # against x265's own frame threads and gets slower, not faster.
    if jobs_value not in ("1", "auto"):
        try:
            jobs_n = int(jobs_value)
        except ValueError:
            print(f"[FATAL] --jobs must be 1, N or auto (got {jobs_value!r})",
                  file=sys.stderr)
            return 2
        jobs_cap = max(2, min(32, (os.cpu_count() or 4) * 2))
        if jobs_n < 1:
            print(f"[FATAL] --jobs must be >= 1 (got {jobs_n}); "
                  f"use 1 for single-threaded.", file=sys.stderr)
            return 2
        if jobs_n > jobs_cap:
            print(f"[FATAL] --jobs {jobs_n} exceeds this machine's cap "
                  f"({jobs_cap} = min(32, 2xCPU)); higher concurrency "
                  f"oversubscribes the encoder's own threads.",
                  file=sys.stderr)
            return 2

    # Dashboard and run header must show the multihw setting that is actually
    # in force: progressive DJI joining forces the ordered single-backend pool.
    effective_multihw = bool(args.experimental_multihw and dji_pipeline is None)
    # dashboard (window unless headless; JSON always written)
    dashboard_json = logs_root / "dashboard.json"
    status = DashboardStatus(dashboard_json)
    if not args.headless:
        spawn_dashboard(dashboard_json, script_dir)

    status.set_meta(
        {
            "encoders": (
                "nvenc+qsv(experimental)"
                if effective_multihw
                else backend.name
            ),
            "preset": args.preset,
            "check": args.check,
            "total": len(sources),
            "gpu": getattr(getattr(backend, "caps", None), "device", ""),
            "jobs": jobs_value,
            "headless": args.headless,
        }
    )

    logger.info("============================================================")
    logger.info("1KeyTranscoder batch start")
    logger.info("Input : %s", input_root)
    logger.info("Output: %s", output_root)
    logger.info("Logs  : %s", logs_root)
    logger.info("Work  : %s", work_root)
    logger.info("Config: %s", config_path)
    logger.info("Backend: %s", backend.name)
    logger.info("Presets: %s", ", ".join(requested))
    logger.info("Files: %d", len(sources))
    logger.info("Check level: %s", args.check)
    logger.info("Jobs: %s", jobs_value)
    if not is_hardware and jobs_value != "1":
        # Disclosed rather than implied. --jobs is honoured by the hardware
        # pools; the software path is still a sequential loop, so a run that
        # asks for concurrency there would otherwise look like it got some.
        logger.warning(
            "[JOBS] --jobs %s has no effect on the software backend "
            "(%s): this path is sequential. Concurrency applies to the "
            "hardware backends (nvenc/qsv).",
            jobs_value, backend.name,
        )
    logger.info("Experimental multihw: %s", effective_multihw)
    logger.info("Headless: %s", args.headless)
    logger.info("Keep work dirs: %s", args.keep_work)
    logger.info("============================================================")

    counters = {"done": 0, "skipped": 0, "failed": 0, "dry-run": 0}

    # ------------------------------------------------------------------
    # Hardware-first decode capability snapshot (probed once per run).
    #
    # Built AFTER the output tree exists so the audit artefact can be saved
    # next to the rigaya caps, and BEFORE any encoding so every command is
    # constructed from the same snapshot the selection used -- otherwise a
    # re-probe could disagree with the plan that was already chosen.
    # ------------------------------------------------------------------
    decode_caps = None
    decode_memo: dict = {}
    try:
        from encoders.hwdecode_ffmpeg import build_caps, save_caps

        decode_caps = build_caps(ffmpeg, logger=logger)
        dc_json, dc_raw = save_caps(decode_caps, work_root / "caps")
        logger.info(
            "DECODE CAPS | ffmpeg=%s | hwaccels=%s | devices=%s",
            decode_caps.ffmpeg_version or "?",
            ",".join(decode_caps.hwaccels) or "none",
            ", ".join(
                f"{d['hwaccel']}[{d['index']}]={d['init']['status']}"
                for d in decode_caps.devices
            ) or "none",
        )
        logger.info("Decode caps files: %s | %s", dc_json, dc_raw)
    except Exception as exc:                       # noqa: BLE001
        # A failed capability probe must not abort the run, and must not be
        # recorded as "hardware unsupported": plan_decode() treats a missing
        # snapshot as no_hw_caps and falls back to software, out loud.
        logger.warning(
            "[DECODE CAPS] probe failed (%s); software decode will be used",
            exc,
        )

    for preset in requested:
        profile = config["profile"][preset]
        logger.info("---------- PRESET %s ----------", preset)

        if not is_hardware:
            # x265 path (sequential; failure records + dashboard status
            # mirror the hardware path)
            for src in sources:
                dst = output_path_for(
                    src, source_root, output_root, preset, multiple_presets
                )
                # 中间产物的容器必须与实际写入的一致: SVT-AV1 走 ffmpeg,
                # 而 ffmpeg 9 的 MOV muxer 不接受 AV1 -> 中间体只能是 MP4;
                # x265 走 MOV。最终交付由 place_final 负责 (同名则改名,
                # 容器不同则无损重封装)。
                part_ext = ".part.mp4" if backend.name == "svtav1" else ".part.mov"
                part_dst = dst.with_name(dst.stem + part_ext)
                file_log = per_file_log_path(
                    src, source_root, logs_root, preset
                )
                file_logger = build_file_logger(file_log)
                if status is not None:
                    status.start(src, preset, backend.name)
                # Whether this iteration will do any work at all: a file whose
                # output already exists is skipped, and creating then deleting a
                # scratch directory for it would be pure noise.
                skipped_existing = dst.is_file() and dst.stat().st_size > 0
                if skipped_existing:
                    logger.info("[SKIP] %s | %s", src, dst)
                    file_logger.info(
                        "SKIP | output already exists | output=%s", dst
                    )
                    counters["skipped"] += 1
                    if status is not None:
                        status.finish(src, "skipped")
                    if dji_pipeline is not None:
                        dji_pipeline.note_finished(src, "skipped")
                    continue
                # Progressive DJI split joining: block until this joined
                # group's source exists (the previous group's encode gates
                # the next join), then start the next join when this encode
                # is near its end.  Ungrouped files return immediately.
                dji_progress = None
                if dji_pipeline is not None:
                    try:
                        dji_pipeline.ensure_ready(src)
                    except Exception as exc:           # noqa: BLE001
                        logger.error("[DJI-JOIN] FATAL: %s", exc)
                        file_logger.error("DJI JOIN FAILED | %s", exc)
                        record_failure(
                            failed_path,
                            source=src, preset=preset,
                            backend_name=backend.name,
                            stage="dji-join", error=str(exc),
                            log_path=str(file_log),
                        )
                        counters["failed"] += 1
                        if status is not None:
                            status.finish(src, "failed")
                        dji_pipeline.note_finished(src, "failed")
                        continue
                    def dji_progress(frames, total, _src=src):
                        dji_pipeline.note_progress(_src, frames, total)
                # Software encoder progress -> dashboard row
                # (frames / total; fps is derived from elapsed in the UI).
                def encode_progress(frames, total, _src=src):
                    if status is not None:
                        status.update(
                            _src, "encoding", "", frames=frames,
                            total_frames=total,
                        )
                    if dji_progress is not None:
                        dji_progress(frames, total)
                # One job = one scratch directory. Bracketed around the whole
                # dispatch so the exit path runs on an exception or Ctrl-C too,
                # which a cleanup call at each return would have missed.
                with job_scratch(
                    work_root=work_root, src=src,
                    keep_work=args.keep_work,
                    preserve_reports=preserve_reports,
                    logger=logger, file_logger=file_logger,
                ):
                    try:
                        prepared = prepare_source(
                            src=src, preset=preset, ffprobe=ffprobe,
                            preprobe_csv=preprobe_csv,
                            preprobe_stream_csv=preprobe_stream_csv,
                            scaling_csv=scaling_csv, profile=profile,
                            classifier=classifier, engine=engine,
                            backend=backend, file_logger=file_logger,
                        )
                    except Exception as exc:
                        logger.error("[PROBE-FAIL] %s | %s", src, exc)
                        file_logger.error("PREPROBE FAILED | %s", exc)
                        record_failure(
                            failed_path,
                            source=src, preset=preset,
                            backend_name=backend.name,
                            stage="probe", error=str(exc),
                            log_path=str(file_log),
                        )
                        counters["failed"] += 1
                        if status is not None:
                            status.finish(src, "failed")
                        if dji_pipeline is not None:
                            dji_pipeline.note_finished(src, "failed")
                        continue
                    if dji_pipeline is not None:
                        # Probe succeeded: this joined group is now really
                        # being encoded, so let the stager produce the next
                        # group in the background.
                        dji_pipeline.note_encode_started(src)
                    file_resize: ResizeSpec | None = None
                    if resize_request is not None:
                        try:
                            file_resize = resolve_resize(
                                resize_request,
                                prepared.src_info.width,
                                prepared.src_info.height,
                            )
                        except ValueError as exc:
                            logger.error("[RESIZE-FAIL] %s | %s", src, exc)
                            file_logger.error("RESIZE FAILED | %s", exc)
                            record_failure(
                                failed_path,
                                source=src, preset=preset,
                                backend_name=backend.name,
                                stage="resize", error=str(exc),
                                log_path=str(file_log),
                            )
                            counters["failed"] += 1
                            if status is not None:
                                status.finish(src, "failed")
                            if dji_pipeline is not None:
                                dji_pipeline.note_finished(src, "failed")
                            continue
                        file_logger.info(
                            "RESIZE | source=%dx%d target=%dx%d algo=%s",
                            prepared.src_info.width, prepared.src_info.height,
                            file_resize.width, file_resize.height,
                            file_resize.algo,
                        )
                        logger.info(
                            "[RESIZE] %s | %dx%d -> %dx%d | %s",
                            src.name,
                            prepared.src_info.width,
                            prepared.src_info.height,
                            file_resize.width, file_resize.height,
                            file_resize.algo,
                        )
                    codec = "av1" if getattr(backend, "name", "") == "svtav1" else "hevc"
                    video_entry = "av01" if codec == "av1" else "hvc1"
                    # One format policy for every path (hardware and software).
                    # The backend computes the same plan when it builds its
                    # command; this log makes the software paths emit the same
                    # FORMAT-PLAN contract as core/batch_hw.py.
                    fmt_plan = plan_output_format(
                        backend=getattr(backend, "name", ""),
                        codec=codec,
                        chroma=prepared.src_info.chroma,
                        depth=prepared.src_info.bit_depth,
                    )
                    logger.info(
                        "[FORMAT-PLAN] source=%s/%d -> encode=%s/%d | "
                        "downgrade=%s | reason=%s",
                        prepared.src_info.chroma, prepared.src_info.bit_depth,
                        fmt_plan.chroma, fmt_plan.depth,
                        fmt_plan.downgrade, fmt_plan.reason,
                    )
                    file_logger.info(
                        "FORMAT_PLAN | source=%s/%d | encode=%s/%d | "
                        "needs_downgrade=%s | reason=%s",
                        prepared.src_info.chroma, prepared.src_info.bit_depth,
                        fmt_plan.chroma, fmt_plan.depth,
                        fmt_plan.downgrade, fmt_plan.reason,
                    )
                    if fmt_plan.downgrade:
                        logger.warning(
                            "[WARNING] %s | 输出格式降级: %s/%d -> %s/%d (%s)",
                            src.name, prepared.src_info.chroma,
                            prepared.src_info.bit_depth, fmt_plan.chroma,
                            fmt_plan.depth, fmt_plan.reason,
                        )
                        file_logger.warning(
                            "CHROMA_DOWNGRADE | %s | source=%s/%d -> "
                            "encode=%s/%d | reason=%s", codec,
                            prepared.src_info.chroma,
                            prepared.src_info.bit_depth, fmt_plan.chroma,
                            fmt_plan.depth, fmt_plan.reason,
                        )

                    # --- hardware-first decode decision (independent of encoder) ---
                    # Sony / DJI / generic are NOT distinguished here: the policy is
                    # hardware-first for every input, and the preservation payloads
                    # are re-added from the bundle by MP4Box afterwards, so they do
                    # not constrain which decoder produced the video track.
                    decode_plan = None
                    if decode_caps is not None:
                        from encoders.hwdecode_ffmpeg import plan_decode

                        decode_plan = plan_decode(
                            caps=decode_caps,
                            ffmpeg=ffmpeg,
                            codec=prepared.src_info.codec,
                            chroma=prepared.src_info.chroma,
                            depth=prepared.src_info.bit_depth,
                            # Encoder target format: a chroma/bit-depth change
                            # must be a GPU-side conversion (scale_cuda /
                            # vpp_qsv) before hwdownload, not CPU swscale.
                            out_chroma=fmt_plan.chroma,
                            out_depth=fmt_plan.depth,
                            # Probe fixtures are small clips keyed by
                            # (codec, chroma, depth, geometry), so they are shared
                            # across runs and live outside the output tree. Putting
                            # them under .1ktwork would accumulate: per-job cleanup
                            # removes only <job_id>/, never the work root, so a
                            # decode_probe/ there would grow with every new format.
                            # `preservation/gpac.py` uses the same system-temp
                            # scratch convention.
                            probe_work_dir=None,
                            memo=decode_memo,
                        )
                        file_logger.info(
                            "DECODE_ROUTE | %s", decode_plan.log_line()
                        )
                        if decode_plan.hardware:
                            logger.info(
                                "[DECODE] %s | %s", src.name, decode_plan.log_line()
                            )
                        for w in decode_plan.warnings:
                            logger.info("[DECODE] %s | %s", src.name, w)
                            file_logger.info("DECODE_NOTE | %s", w)

                    if file_resize is not None and decode_plan is None:
                        # Scaling must not disappear when capability probing is
                        # unavailable: fall back to a software decode + CPU
                        # scale rather than emit an unscaled file.
                        from encoders.hwdecode_ffmpeg import plan_software

                        decode_plan = plan_software(
                            "decode_caps_unavailable_for_resize",
                            "decode capability probe unavailable; using "
                            "software decode + CPU scaling",
                            codec=prepared.src_info.codec,
                            chroma=prepared.src_info.chroma,
                            depth=prepared.src_info.bit_depth,
                        )
                        file_logger.info(
                            "DECODE_ROUTE | %s", decode_plan.log_line())

                    quality_csv = (
                        logs_root / "quality_samples.csv"
                        if args.check == "full" else None
                    )
                    # Metadata preservation policy is shared with the hardware
                    # path (preservation/policy.py): same detectors, same
                    # precedence for --no-metadata / --preserve-metadata /
                    # split-join staging / DJI Action default, same log lines.
                    # --no-metadata is the metadata policy, NOT a decode switch:
                    # hardware-first decode was already decided above and is
                    # unaffected; only the container-rebuild pipeline changes.
                    # Skipping preservation must never be read as "skip
                    # validation": probe, encode rc, non-empty output, ffprobe
                    # readability, audio copy, place_final and frame checks all
                    # still run.
                    join_tool = dji_preserve_sources.get(src.resolve())
                    metadata_plan = resolve_metadata_plan(
                        streams=prepared.streams,
                        gpac=gpac,
                        src=src,
                        no_metadata=bool(getattr(args, "no_metadata", False)),
                        preserve_metadata=bool(
                            getattr(args, "preserve_metadata", False)
                        ),
                        forced_join=src.resolve() in dji_preserve_sources,
                        join_tool=join_tool,
                    )
                    log_metadata_plan(metadata_plan, src=src, logger=logger,
                                      file_logger=file_logger)
                    if metadata_plan.is_sony and metadata_plan.preserve:
                        result = encode_one_sony(
                            src=src, dst=dst, prepared=prepared, profile=profile,
                            preset=preset, backend=backend, engine=engine,
                            ffmpeg=ffmpeg, ffprobe=ffprobe,
                            postprobe_csv=postprobe_csv,
                            postprobe_stream_csv=postprobe_stream_csv,
                            gpac=gpac, gyroflow=gyroflow, work_root=work_root,
                            check_level=args.check, codec=codec,
                            quality_opts=quality_opts,
                            quality_csv=quality_csv,
                            channel_sync=channel_sync_enabled,
                            channel_sync_opts=channel_sync_opts,
                            logger=logger, file_logger=file_logger,
                            dry_run=args.dry_run,
                            decode_plan=decode_plan,
                            resize=file_resize,
                            progress_cb=encode_progress,
                        )
                    elif metadata_plan.is_dji and metadata_plan.preserve:
                        result = encode_one_dji_x265(
                            src=src, dst=dst, prepared=prepared, profile=profile,
                            preset=preset, backend=backend, engine=engine,
                            ffmpeg=ffmpeg, ffprobe=ffprobe,
                            postprobe_csv=postprobe_csv,
                            postprobe_stream_csv=postprobe_stream_csv,
                            gpac=gpac, gyroflow=gyroflow, work_root=work_root,
                            check_level=args.check, video_entry=video_entry,
                            quality_opts=quality_opts,
                            quality_csv=quality_csv,
                            channel_sync=channel_sync_enabled,
                            channel_sync_opts=channel_sync_opts,
                            logger=logger, file_logger=file_logger,
                            dry_run=args.dry_run,
                            decode_plan=decode_plan,
                            resize=file_resize,
                            progress_cb=encode_progress,
                        )
                    else:
                        result = encode_one(
                            src=src, dst=dst, part_dst=part_dst,
                            prepared=prepared, ffmpeg=ffmpeg, ffprobe=ffprobe,
                            postprobe_csv=postprobe_csv,
                            postprobe_stream_csv=postprobe_stream_csv,
                            profile=profile, preset=preset, backend=backend,
                            engine=engine, check_level=args.check,
                            quality_opts=quality_opts,
                            quality_csv=quality_csv,
                            channel_sync=channel_sync_enabled,
                            channel_sync_opts=channel_sync_opts,
                            audio_plan_request=audio_plan_request,
                            gpac=gpac,
                            work_dir=work_root / job_id_for(src),
                            logger=logger,
                            file_logger=file_logger, dry_run=args.dry_run,
                            decode_plan=decode_plan,
                            resize=file_resize,
                            # Classic software paths share one stream policy
                            # regardless of codec: video + audio + subtitles.
                            # FFmpeg's MP4 muxer cannot write a codec=none/stts
                            # data track (AV1 intermediate is MP4), so keeping
                            # it would make AV1 fail while x265 succeeds.  The
                            # dedicated Sony/DJI preservation paths are the only
                            # metadata carriers.
                            drop_metadata_streams=True,
                            progress_cb=encode_progress,
                        )
                    if result == "failed":
                        record_failure(
                            failed_path,
                            source=src, preset=preset,
                            backend_name=backend.name,
                            stage="encode", error="see per-file log",
                            log_path=str(file_log),
                        )
                    counters[result] += 1
                    if status is not None:
                        status.finish(src, result)
                    if dji_pipeline is not None:
                        dji_pipeline.note_finished(src, result)
            continue

        # hardware backend(s)
        try:
            hw_scaling_path = resolve_config_file(
                script_dir, getattr(args, "scaling_config", None),
                "x265_scaling.json")
        except Exception:                              # noqa: BLE001
            hw_scaling_path = None
        ctx = BatchCtx(
            preset=preset,
            profile=profile,
            ffprobe=ffprobe,
            gpac=gpac,
            gyroflow=gyroflow,
            input_root=source_root,
            output_root=output_root,
            logs_root=logs_root,
            work_root=work_root,
            preserve_reports=preserve_reports,
            preprobe_csv=preprobe_csv,
            preprobe_stream_csv=preprobe_stream_csv,
            postprobe_csv=postprobe_csv,
            postprobe_stream_csv=postprobe_stream_csv,
            multiple_presets=multiple_presets,
            keep_work=args.keep_work,
            no_downgrade=args.no_downgrade,
            # Hardware decode for NVENC/QSV is the encoders' *own* reader,
            # resolved per file by encoders.hwdecode.route_decode from the
            # **source class**: Sony -> --avsw before any attempt (the deployed
            # reader drops leading pictures on XAVC), everything else -> --avhw
            # on the deployed binary, with the integrity gate deciding whether
            # the result may be delivered. There is no FFmpeg frame feed on
            # this path (the x265/SVT-AV1 paths use FFmpeg's NVDEC/QSV
            # directly, above), and no patched research build is required.
            hw_decode="auto",
            hw_decode_memo=decode_memo,
            check_level=args.check,
            hw_scaling_path=hw_scaling_path,
            resize=resize_request,
            ffmpeg=ffmpeg,
            quality_opts=quality_opts,
            channel_sync=channel_sync_enabled,
            channel_sync_opts=channel_sync_opts,
            async_pipeline=bool(getattr(args, "async_pipeline", False)),
            preserve_metadata=bool(getattr(args, "preserve_metadata", False)),
            preserve_metadata_sources=dji_preserve_sources,
            # --no-metadata is the metadata policy and must also bind on the
            # hardware path: Sony/DJI fall through to video+audio only, while
            # hardware-first decode and integrity checks stay untouched.
            no_metadata=bool(getattr(args, "no_metadata", False)),
            dry_run=args.dry_run,
            failed_path=failed_path,
            status=status,
            # Progressive DJI split joining (None unless --dji-join detected
            # groups): the hardware worker ensures a joined source exists
            # before probing it, forwards encoder progress so the next join
            # can be armed, and releases the source after delivery.
            dji_stager=dji_pipeline,
            async_integrity=bool(
                getattr(args, "async_integrity", True)
            ) and not effective_multihw,
            video_handoff=_audio_plan_handoff(
                audio_plan_request=audio_plan_request,
                ffmpeg=ffmpeg,
                ffprobe=ffprobe,
                logger=logger,
            ),
        )

        if effective_multihw:
            if len(multihw_backends) >= 2:
                # jobs_value is passed here too: multihw obeys the same global
                # resource budget as the single-backend pool rather than
                # letting two per-backend controllers add up.
                round_counters = run_multihw_pool(
                    ctx, backend, backend_qsv, sources, logger, jobs_value
                )
            else:
                # Only one backend is usable: a single-backend pool with
                # --jobs semantics is strictly better than a dual pool
                # where one queue is always empty.
                round_counters = run_hw_pool(
                    ctx, backend, sources, logger, jobs_value
                )
        else:
            # Progressive DJI joining needs the joined groups to be encoded
            # in plan order, so it deliberately uses the single-backend pool
            # even when --experimental-multihw was requested (warned above).
            round_counters = run_hw_pool(
                ctx, backend, sources, logger, jobs_value
            )

        for key, value in round_counters.items():
            counters[key] += value

    status.mark_finished()

    # DJI split-join staging lifecycle: every joined source is reclaimed as
    # soon as its encode is delivered; the remaining staging tree (hardlinks
    # plus any failed/never-joined groups) is removed after a fully
    # successful run.  A failed run, a join failure or
    # --dji-join-keep-temp keeps it so the joins can be inspected/retried
    # without re-reading every source again.
    if dji_pipeline is not None:
        paths = dji_pipeline.write_report()
        logger.info("[DJI-JOIN] joined report | %s",
                    paths.get("joined", paths["plan"]))
        if (
            getattr(args, "dji_join_keep_temp", False)
            or counters["failed"]
            or dji_pipeline.error is not None
        ):
            logger.info(
                "[DJI-JOIN] staging kept | %s (failed=%d, keep-temp=%s, "
                "join_error=%s)",
                dji_pipeline.root, counters["failed"],
                bool(getattr(args, "dji_join_keep_temp", False)),
                bool(dji_pipeline.error is not None),
            )
            dji_pipeline.close(keep=True)
        else:
            release_staging()
            logger.info("[DJI-JOIN] staging removed | %s", dji_pipeline.root)

    logger.info("============================================================")
    logger.info(
        "Finished | done=%d skipped=%d failed=%d dry-run=%d",
        counters["done"], counters["skipped"],
        counters["failed"], counters["dry-run"],
    )
    logger.info("Total log: %s", total_log)
    logger.info("Preprobe CSV: %s", preprobe_csv)
    logger.info("Postprobe CSV: %s", postprobe_csv)
    logger.info("Scaling CSV: %s", scaling_csv)
    logger.info("Preservation reports: %s", preserve_reports)
    logger.info("Failed files list: %s", failed_path)
    logger.info("Dashboard data: %s", dashboard_json)
    logger.info("============================================================")

    return 1 if counters["failed"] else 0
