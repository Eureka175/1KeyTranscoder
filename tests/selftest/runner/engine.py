#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Suite 注册表 + 执行器.

职责边界 (严格):
  * registry  : suite 名 -> [(显示名, 可调用对象)] 的声明与查询;
  * executor  : 按 level 展开 suite, 顺序执行, 兜住异常。

本模块**不**包含任何音频算法 / ffmpeg fixture / 具体测试数据 / AudioPlan
构造 / channel_sync 断言 —— 那些全部在 fixtures/ 与 suites/ 下。
"""

from __future__ import annotations

import time
from typing import Callable

from .. import paths

SuiteFn = Callable[[], None]

#: level -> 实际执行的 suite 序列。`all` 是 `full` 的既有别名 (未改变)。
LEVELS: dict[str, list[str]] = {
    "unit": ["unit"],
    "toolchain": ["unit", "toolchain"],
    "full": ["unit", "toolchain", "full"],
    "all": ["unit", "toolchain", "full"],
}

#: 兼容别名 (CLI 里 `--level all` 与 `--level full` 等价)。
LEVEL_ALIASES: dict[str, str] = {"all": "full"}


def build_registry() -> dict[str, list[tuple[str, SuiteFn]]]:
    """构建 suite 注册表.

    这里是**唯一**的"测试发现"入口。每个 suite 的显示名与重构前逐字一致,
    因此报告里的用例名不变 (外部若按名字过滤报告, 不会被打断)。
    显示名沿用旧命名 (`audio model v0.7.1`, `channel-sync P1` …) —— 命名
    体系迁移是独立议题, 不属于本次结构重构。
    """
    from ..suites import (
        audio_encode, audio_external, audio_format, audio_integration,
        audio_2ch_policy, audio_mix, audio_model, audio_retention, audio_route,
        archive_repair, audio_selection, audio_sync, audio_timeline,
        channel_sync, cli, codecs, container_flags, core, dji_join,
        dji_metadata,
        hardware, hardware_audio, hwdecode_results, long_take, pipeline,
        production_output, native_decode, source_contract, toolchain,
        workdir, gpu_align, v0924_followups,
    )
    # v0.9.24: the watchfolder rework ships its own suite module.  Keep the
    # registry importable even if that separate module is not present (the
    # entry is only appended when it exists, never silently replaced).
    try:
        from ..suites import watchfolder as _watchfolder_suite
    except ImportError:                            # pragma: no cover
        _watchfolder_suite = None

    return {
        "unit": [
            ("color/token", core.l1_color),
            ("caps", core.l1_caps),
            ("hw/plan/classify/flags", core.l1_hw),
            ("probe/paths", core.l1_probe_paths),
            ("container/format policy", core.l1_container_format),
            ("classifier/scaling", core.l1_classifier_scaling),
            ("gpac/dji", core.l1_gpac_dji),
            ("integrity/pix_fmt geometry", core.l1_integrity_geometry),
            ("dashboard timing", core.l1_dashboard_timing),
            ("gpu_align policy/parity", gpu_align.l1_gpu_align),
            ("gpu_align fallback/availability",
             gpu_align.l1_gpu_align_fallback),
            ("gpu_pipeline runtime/observability",
             gpu_align.l1_gpu_pipeline_runtime),
            ("gpac/paths", core.l1_gpac_paths),
            ("tkhd 轨道标志/alternate group (PR 多音轨)",
             container_flags.l1_track_flags),
            ("DJI 元数据默认策略 (仅 Action 保留)",
             dji_metadata.l1_dji_metadata_policy),
            ("DJI 分段连接 (--dji-join) 契约",
             dji_join.l1_dji_join_contract),
            ("2CH 有效默认跳过对齐 (4CH 中 2 静音)",
             audio_2ch_policy.l1_two_channel_only_policy),
            ("归档修复检查器/一键状态机",
             archive_repair.l1_archive_repair_checker),
            ("x265 P0", codecs.l1_x265),
            ("NVENC dynamic VBV", codecs.l1_nvenc_dynamic_vbv),
            ("hardware resize", codecs.l1_hardware_resize),
            ("quality/versions", core.l1_quality),
            ("workdir lifecycle", workdir.l1_workdir),
            ("native decode routing", native_decode.l1_native_decode),
            ("hwdecode result aggregation", hwdecode_results.l1_hwdecode_results),
            ("source classification contract", source_contract.l1_source_contract),
            ("channel-sync", channel_sync.l1_channel_sync),
            ("channel-sync P1", channel_sync.l1_channel_sync_p1),
            ("channel-sync 分组锚点 (opt-in)",
             channel_sync.l1_channel_sync_groups),
            ("remux 契约 (check 路由/fast restore/依赖倒置)",
             channel_sync.l1_remux_contract),
            ("复检双维 (相对容差 / 全片多窗)",
             channel_sync.l1_recheck_knobs),
            ("长镜头窗级漂移测量 (measure_window_delays)",
             long_take.l1_long_take_window_delays),
            ("长镜头参考算法 (drift_rebuild + 分数插值)",
             long_take.l1_long_take_reference_algorithm),
            ("audio model v0.7.1", audio_model.l1_audio_model),
            ("audio select/map v0.7.1", audio_selection.l1_audio_selection),
            ("audio timeline v0.7.1", audio_timeline.l1_audio_timeline),
            ("audio sync offset v0.7.1", audio_timeline.l1_audio_sync_offset),
            ("audio route v0.7.1", audio_route.l1_audio_route),
            ("audio wav export v0.7.1", audio_route.l1_audio_wav_export),
            ("audio chunk invariance v0.7.1",
             audio_route.l1_audio_chunk_invariance),
            ("audio mix v0.7.1", audio_mix.l1_audio_mix),
            ("audio mix invariance v0.7.1",
             audio_mix.l1_audio_mix_invariance),
            ("audio sync (arbitrary reference)", audio_sync.l1_audio_sync),
            ("audio retention/mp4 v0.8 (Phase 4A)",
             audio_retention.l1_audio_retention),
            ("audio encode/compose v0.8 (Phase 4B)",
             audio_encode.l1_audio_encode),
            ("audio production output v0.8 (Phase 4C)",
             production_output.l1_production_output),
            ("audio format/alignment v0.8 (Phase 5)",
             audio_format.l1_audio_format),
            ("audio external v0.8 (Phase 5)",
             audio_external.l1_audio_external),
            ("hardware audio plan (post-v0.8.0)",
             hardware_audio.l1_hardware_audio),
            ("av1", codecs.l1_av1),
            ("cli v0.6.2", cli.l1_cli_v062),
        ],
        "toolchain": [
            ("toolchain", toolchain.l2_toolchain),
            ("file-level meta", toolchain.l2_file_level_meta),
            ("tkhd 轨道标志 (真实 muxer 输出)",
             container_flags.l2_track_flags),
            ("DJI 元数据默认策略 (真实样本)",
             dji_metadata.l2_dji_metadata_policy),
            ("DJI 分段检测 (真实 202611 素材)",
             dji_join.l2_dji_join_detection),
        ],
        "full": [
            ("pipeline", pipeline.l3_pipeline),
            ("container format (hw MOV intermediate)",
             hardware.l3_container_format),
            ("audio model probe v0.7.1",
             audio_integration.l3_audio_probe),
            ("audio select/map v0.7.1",
             audio_integration.l3_audio_selection),
            ("audio pcm/wav v0.7.1",
             audio_integration.l3_audio_process),
            ("audio mix v0.7.1", audio_integration.l3_audio_mix),
            ("audio sync (arbitrary reference)",
             audio_integration.l3_audio_sync),
            ("channel-sync P1 E2E", hardware.l3_channel_sync_p1),
            ("channel-sync P1 算法级", hardware.l3_channel_sync_p1_algo),
            ("audio retention/mp4 v0.8 (Phase 4A)",
             audio_retention.l3_audio_retention),
            ("audio encode/compose v0.8 (Phase 4B)",
             audio_encode.l3_audio_encode),
            ("audio production output v0.8 (Phase 4C)",
             production_output.l3_production_output),
            ("audio format/alignment v0.8 (Phase 5)",
             audio_format.l3_audio_format),
            ("audio external v0.8 (Phase 5)",
             audio_external.l3_audio_external),
            ("hardware audio plan (post-v0.8.0)",
             hardware_audio.l3_hardware_audio),
            ("DJI 分段无损连接 (真实裁片)",
             dji_join.l3_dji_join_real_media),
            # v0.9.24 follow-up regression (help/dashboard/cancel/decode
            # policy/hardware conversion/creation times/gyroflow guards).
            ("v0.9.24 follow-ups", v0924_followups.v0924_followups),
            # v0.9.24 watchfolder rework: standalone end-to-end suite.
            *([("watchfolder (standalone suite)",
                _watchfolder_suite.l3_watchfolder)]
              if _watchfolder_suite is not None else []),
        ],
    }


def run_levels(
    levels: list[str],
    registry: dict[str, list[tuple[str, SuiteFn]]],
) -> None:
    """按给定顺序执行 suite; 单个 suite 抛异常不中断其余 suite。"""
    for lvl in levels:
        print(f"\n########## 测试深度 {lvl.upper()} ##########")
        for name, fn in registry[lvl]:
            paths.CURRENT_LEVEL = lvl
            t0 = time.monotonic()
            try:
                fn()
            except Exception as exc:      # noqa: BLE001 - 报告而不是中断
                paths.record(
                    f"{name} (异常)", False,
                    f"{type(exc).__name__}: {exc}", level=lvl,
                )
            print(f"  [{lvl}] {name} — {time.monotonic() - t0:.1f}s")


__all__ = ["LEVELS", "LEVEL_ALIASES", "build_registry", "run_levels"]
