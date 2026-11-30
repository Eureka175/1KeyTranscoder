#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""编码管线 (x265 legacy / Sony / DJI x265) — 从 1kt.py 拆出的模块。

1kt.py 只保留 CLI 入口与调度; 具体编码实现、probe 准备、音频计划应用都在
本模块。硬件路径的批量调度在 core/batch_hw.py。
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


# ---------------------------------------------------------------------------
# x265 legacy path (manual --encoder x265 only; never auto-selected)
# ---------------------------------------------------------------------------

def run_ffmpeg(
    cmd: list[str],
    raw_log_path: Path,
    total_frames: int,
    file_logger: logging.Logger,
    progress_cb: Callable[[int, int], None] | None = None,
) -> tuple[int | None, float]:
    """Run one FFmpeg command with live progress.

    ``progress_cb(current_frame, total_frames)`` is invoked for every
    ``frame=`` line; the DJI progressive stager uses it to arm the next
    split group's lossless join shortly before this encode finishes.
    """
    import re
    import time

    from core.cancel import is_stopped, register_process, unregister_process

    started = time.monotonic()
    last_console = 0.0
    last_logged_progress = 0.0

    proc: subprocess.Popen[str] | None = None
    try:
        with raw_log_path.open("w", encoding="utf-8", errors="replace") as raw_log:
            proc = subprocess.Popen(
                cmd,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
            )
            register_process(proc)
            assert proc.stderr is not None
            for raw_line in proc.stderr:
                if is_stopped():
                    raise KeyboardInterrupt
                line = raw_line.rstrip("\r\n")
                raw_log.write(line + "\n")
                raw_log.flush()

                frame_match = re.search(r"frame=\s*([0-9]+)", line)
                bitrate_match = re.search(
                    r"bitrate=\s*([0-9.]+)\s*kbits/s",
                    line,
                    re.IGNORECASE,
                )
                if not frame_match:
                    continue
                current_frame = int(frame_match.group(1))
                if progress_cb is not None:
                    try:
                        progress_cb(current_frame, total_frames)
                    except Exception:                  # noqa: BLE001
                        # Progress is advisory: a stager failure must not
                        # break an encode that is otherwise fine.
                        pass
                elapsed = time.monotonic() - started
                bitrate = (
                    float(bitrate_match.group(1))
                    if bitrate_match
                    else None
                )
                now = time.monotonic()
                if now - last_console >= 1.0:
                    total = str(total_frames) if total_frames > 0 else "?"
                    bitrate_text = (
                        f"{bitrate:.1f} kbps"
                        if bitrate is not None
                        else "N/A"
                    )
                    try:
                        print(
                            f"\r[PROGRESS] {current_frame} frames / "
                            f"{total} frames total | "
                            f"{elapsed:.1f} sec elapsed | "
                            f"{bitrate_text}          ",
                            end="",
                            flush=True,
                        )
                    except OSError:
                        pass
                    last_console = now
                if now - last_logged_progress >= 10.0:
                    file_logger.info(
                        "PROGRESS | frames=%d/%s | elapsed=%.3f sec | "
                        "bitrate=%s kbps",
                        current_frame,
                        total_frames if total_frames > 0 else "?",
                        elapsed,
                        (
                            f"{bitrate:.1f}"
                            if bitrate is not None
                            else "N/A"
                        ),
                    )
                    last_logged_progress = now
            return_code = proc.wait()
        try:
            print()
        except OSError:
            pass
        return return_code, time.monotonic() - started
    except KeyboardInterrupt:
        try:
            print()
        except OSError:
            pass
        file_logger.warning(
            "INTERRUPTED | elapsed=%.3f sec",
            time.monotonic() - started,
        )
        if proc is not None:
            try:
                proc.kill()
                proc.wait(timeout=5)
            except Exception:
                pass
        raise
    except Exception:
        try:
            print()
        except OSError:
            pass
        file_logger.exception(
            "EXECUTION FAILED | elapsed=%.3f sec",
            time.monotonic() - started,
        )
        return None, time.monotonic() - started
    finally:
        if proc is not None:
            unregister_process(proc)


class Prepared:
    def __init__(
        self,
        summary: dict[str, Any],
        streams: list[dict[str, Any]],
        src_info,
        classification,
        effective: EffectiveParams,
    ) -> None:
        self.summary = summary
        self.streams = streams
        self.src_info = src_info
        self.classification = classification
        self.effective = effective


def prepare_source(
    *,
    src: Path,
    preset: str,
    ffprobe: Path,
    preprobe_csv: Path,
    preprobe_stream_csv: Path,
    scaling_csv: Path,
    profile: dict[str, Any],
    classifier,
    engine,
    backend,
    file_logger: logging.Logger,
) -> Prepared:
    from core.logging_utils import (
        PRE_CSV_FIELDS,
        STREAM_CSV_FIELDS,
        append_rows,
        make_stream_rows,
        make_summary_csv_row,
    )

    source_summary, source_streams = probe_source(ffprobe, src)
    append_csv(
        preprobe_csv, PRE_CSV_FIELDS,
        make_summary_csv_row(src, source_summary, preset),
    )
    append_rows(
        preprobe_stream_csv, STREAM_CSV_FIELDS,
        make_stream_rows(src, source_streams, preset),
    )

    src_info = build_source_info(src, source_summary, source_streams)
    if src_info.chroma == "mono":
        raise ValueError(
            "mono sources are not supported; use a 4:2:0/4:2:2/4:4:4 source"
        )
    classification = classifier.classify(src_info)
    effective = engine.build(
        profile, preset, src_info, classification,
        param_order=backend.param_order,
        format_fixed=backend.format_fixed,
    )
    append_csv(
        scaling_csv, SCALING_CSV_FIELDS,
        make_scaling_csv_row(src, preset, effective),
    )
    return Prepared(
        source_summary, source_streams, src_info,
        classification, effective,
    )


def log_encode_header(
    *,
    logger: logging.Logger,
    file_logger: logging.Logger,
    src: Path,
    preset: str,
    prepared: Prepared,
    engine,
    effective_params: dict[str, Any],
    cmd: list[str],
) -> None:
    from core.logging_utils import format_mb

    source_summary = prepared.summary
    src_info = prepared.src_info
    classification = prepared.classification
    effective = prepared.effective

    logger.info(
        "[START] %s | preset=%s | fps=%.6f | frames=%s | LA-cap=%d",
        src, preset, source_summary["fps"],
        source_summary["total_frames"] or "?", engine.la_cap,
    )
    logger.info(
        "[SOURCE] size=%s MB | duration=%.3f sec | bitrate=%.3f kbps | "
        "streams=%d",
        format_mb(source_summary["source_size_bytes"]),
        source_summary["duration"],
        source_summary["container_bitrate_kbps"],
        source_summary["stream_count"],
    )
    logger.info(
        "[CLASS] %s | class=%s | normalized_ob=%.6f bits/pixel-frame",
        src.name, classification.source_class, classification.normalized_ob,
    )
    logger.info(
        "[SCALING] spatial=%.6f | temporal=%.6f | pixel_rate=%.6f",
        effective.spatial_factor, effective.temporal_factor,
        effective.pixel_rate_factor,
    )
    logger.info("[COMMAND] %s", subprocess.list2cmdline(cmd))
    file_logger.info(
        "SOURCE | path=%s | size=%s MB | duration=%.3f sec | fps=%.9f | "
        "frames=%s",
        src, format_mb(source_summary["source_size_bytes"]),
        source_summary["duration"], source_summary["fps"],
        source_summary["total_frames"] or "?",
    )
    file_logger.info(
        "SOURCE_FORMAT | %sx%s | codec=%s | profile=%s | pix_fmt=%s | "
        "bit_depth=%d | chroma=%s | OB=%.3f kbps",
        src_info.width, src_info.height, src_info.codec, src_info.profile,
        src_info.pix_fmt, src_info.bit_depth, src_info.chroma,
        src_info.ob_kbps,
    )
    file_logger.info(
        "CLASSIFICATION | source_class=%s | normalized_ob=%.6f | "
        "evidence=%s",
        classification.source_class, classification.normalized_ob,
        classification.evidence,
    )
    file_logger.info("COMMAND | %s", subprocess.list2cmdline(cmd))
    file_logger.info(
        "EFFECTIVE_X265 | %s",
        json.dumps(effective_params, ensure_ascii=False, sort_keys=True),
    )


def _apply_audio_plan(
    *,
    src: Path,
    video: Path,
    video_container: str,
    dst: Path,
    work_dir: Path,
    audio_plan_request,
    ffmpeg: Path,
    ffprobe: Path,
    logger: logging.Logger,
    file_logger: logging.Logger,
) -> tuple[bool, bool, str]:
    """显式音频计划: **一个**实现, 软件与硬件后端共用 (v0.8.0+)。

    返回 `(ok, applied, detail)`:

    * `ok=False`  -> 计划被拒绝/编排失败。调用方必须**明确失败**, 绝不忽略计划
                     继续输出 (否则用户会以为计划生效了);
    * `applied=True`  -> 最终文件已经写好;
    * `applied=False` -> "没有要做的事"(空计划), 调用方保持既有路径原样。

    为什么软件与硬件必须共用这一个函数: §11/§26 要求"同一个 AudioPlan, 换视频
    后端不得改变音频结果"。两条路径各写一遍是唯一能破坏这个性质的方式。

    ⚠️ 本函数是 `1kt.py` 里**唯一**触达音频域的地方, 且只通过
    `production.output` —— 生产入口不认识 `AudioPlan` / `AudioTimeline` /
    `AudioEncoder`, 只转交一个不透明的请求对象。
    """
    from production.output import (
        VideoOutputArtifact,
        produce_audio_output,
        resolve_source_audio_plan,
    )

    try:
        candidate = resolve_source_audio_plan(
            ffprobe, src, audio_plan_request, source_id=AUDIO_SOURCE_ID,
        )
    except Exception as exc:                         # noqa: BLE001
        logger.error("[AUDIO-FAIL] %s | %s", src, exc)
        file_logger.error("AUDIO PLAN REJECTED | %s", exc)
        return False, False, str(exc)

    outcome = produce_audio_output(
        plan=candidate,
        video=VideoOutputArtifact(
            path=str(video), container=video_container, label="encoded",
        ),
        output_path=dst,
        audio_source=src,
        ffmpeg=ffmpeg,
        ffprobe=ffprobe,
        work_dir=work_dir,
        request=audio_plan_request,
        log=lambda msg: logger.info("[AUDIO] %s | %s", src.name, msg),
    )
    file_logger.info(
        "AUDIO_OUTPUT | %s | %s",
        outcome.path.value,
        json.dumps(outcome.summary(), ensure_ascii=False),
    )
    if not outcome.ok:
        logger.error(
            "[AUDIO-FAIL] %s | %s | %s",
            src, outcome.reasons,
            [e.get("detail") for e in outcome.errors],
        )
        file_logger.error(
            "AUDIO OUTPUT FAILED | %s",
            json.dumps(outcome.errors, ensure_ascii=False),
        )
        return False, False, ", ".join(outcome.reasons)
    if outcome.applied and Path(outcome.output_path) != dst:
        # Composer 写到了别处: 不猜, 明确报错 (调用方会删掉中间产物)。
        file_logger.error(
            "AUDIO OUTPUT PATH MISMATCH | %s != %s",
            outcome.output_path, dst,
        )
        return False, False, "audio output path mismatch"
    return True, bool(outcome.applied), outcome.path.value


def _audio_plan_handoff(
    *,
    audio_plan_request,
    ffmpeg: Path,
    ffprobe: Path,
    logger: logging.Logger,
) -> Any:
    """给硬件批量层用的"接手最终输出"钩子 (v0.8.0+)。

    硬件批量层只传一个 `VideoHandoff` (源 / 视频产物 / 目标 / 工作目录), 不知道
    音频的存在; 音频域也完全不知道视频是 NVENC 还是 QSV 编的。两侧因此保持
    零耦合:

        NVENC / QSV  ->  VideoHandoff  ->  (本钩子)  ->  production.output

    钩子内部与软件路径调用**同一个** `_apply_audio_plan`, 所以同一个计划在
    x265 / SVT-AV1 / NVENC / QSV 上必须得到相同的音频结构。
    """
    if audio_plan_request is None:
        return None

    def hook(request: Any) -> Any:
        from core.batch_hw import HandoffOutcome

        file_logger = getattr(request, "file_logger", None) or logger
        try:
            ok, applied, detail = _apply_audio_plan(
                src=request.source,
                video=request.video,
                video_container="mp4",
                dst=request.output,
                work_dir=request.work_dir / "audio",
                audio_plan_request=audio_plan_request,
                ffmpeg=ffmpeg,
                ffprobe=ffprobe,
                logger=logger,
                file_logger=file_logger,
            )
        except Exception as exc:                     # noqa: BLE001
            logger.exception("[AUDIO-FAIL] %s", request.source)
            return HandoffOutcome(
                ok=False, applied=False,
                detail=f"{type(exc).__name__}: {exc}",
                errors=[str(exc)],
            )
        return HandoffOutcome(
            ok=ok, applied=applied,
            detail=detail if (not ok or applied) else "audio plan disabled",
            errors=[] if ok else [detail],
        )

    return hook


def encode_one(
    *,
    src: Path,
    dst: Path,
    part_dst: Path,
    prepared: Prepared,
    ffmpeg: Path,
    ffprobe: Path,
    postprobe_csv: Path,
    postprobe_stream_csv: Path,
    profile: dict[str, Any],
    preset: str,
    backend,
    engine,
    check_level: str = "basic",
    quality_opts: dict[str, Any] | None = None,
    quality_csv: Path | None = None,
    channel_sync: bool = False,
    channel_sync_opts: dict[str, Any] | None = None,
    audio_plan_request=None,
    gpac: Any = None,
    work_dir: Path | None = None,
    logger: logging.Logger,
    file_logger: logging.Logger,
    dry_run: bool,
    decode_plan: Any = None,
    resize: ResizeSpec | None = None,
    drop_metadata_streams: bool = False,
    progress_cb: Callable[[int, int], None] | None = None,
) -> str:
    """Classic single-pass (x265/svtav1 software backends). At
    check_level='full' the PSNR/SSIM sample gates delivery; with
    channel_sync the fixed audio replaces the copied audio post-encode.

    With an explicit audio plan the same encoder command is derived into a
    video-only one and the audio is produced separately, then composed at the
    end (Phase 4C). Without a plan nothing here changes.

    ``drop_metadata_streams`` is the metadata-skip policy (``--no-metadata`` /
    DJI non-Action default): the encoder command then keeps only the main
    video + audio + subtitles, because camera data tracks and attached cover
    pictures cannot survive FFmpeg's MOV intermediate anyway.

    ``decode_plan`` is the hardware-first decode decision (see
    ``encoders/hwdecode_ffmpeg.plan_decode``). It is applied to the argv here
    rather than inside the encoder backend, so that "which decoder" and
    "which encoder" stay independent: selecting x265 must not force software
    decode."""
    from core.paths import safe_unlink

    safe_unlink(part_dst)
    safe_unlink(part_dst.with_name(part_dst.name + ".ffmpeg.log"))

    source_summary = prepared.summary
    cmd, effective_params = backend.build_command(
        ffmpeg, src, part_dst, profile, prepared.effective,
        source_summary["video_streams"], prepared.src_info,
        drop_metadata_streams=drop_metadata_streams,
    )
    if decode_plan is not None:
        from encoders.hwdecode_ffmpeg import apply_decode_plan

        cmd = apply_decode_plan(cmd, decode_plan, src, resize=resize)
        file_logger.info("DECODE_ROUTE | %s", decode_plan.log_line())
    # 显式音频计划: 视频产物必须独立, 否则 Composer 没有可编排的视频输入。
    # 派生只去掉音频 token, 不碰任何编码参数 (视频 bitstream 因此不变)。
    if audio_plan_request is not None:
        from production.output import derive_video_only_command

        cmd = derive_video_only_command(cmd)
    log_encode_header(
        logger=logger, file_logger=file_logger, src=src, preset=preset,
        prepared=prepared, engine=engine,
        effective_params=effective_params, cmd=cmd,
    )
    if dry_run:
        file_logger.info("DRY-RUN | no encode performed.")
        return "dry-run"

    dst.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg_log = part_dst.with_name(part_dst.name + ".ffmpeg.log")
    return_code, elapsed = run_ffmpeg(
        cmd, ffmpeg_log, source_summary["total_frames"], file_logger
    )
    if return_code is None:
        logger.warning("[INTERRUPTED/EXEC-FAIL] %s", src)
        safe_unlink(part_dst)
        return "failed"
    if return_code != 0:
        logger.error("[FAIL] return=%d | elapsed=%.3f sec | %s",
                     return_code, elapsed, src)
        file_logger.error("FAILED | return=%d | elapsed=%.3f sec",
                          return_code, elapsed)
        safe_unlink(part_dst)
        return "failed"
    if not part_dst.is_file() or part_dst.stat().st_size <= 0:
        logger.error("[FAIL] ffmpeg returned 0 but output is missing/empty | %s",
                     src)
        file_logger.error("FAILED | ffmpeg returned 0 but output missing/empty")
        safe_unlink(part_dst)
        return "failed"

    # PSNR/SSIM quality sample (check=full) gates delivery
    if check_level == "full":
        from preservation.quality import run_quality_sample

        q = run_quality_sample(
            original=src,
            final=part_dst,
            ffmpeg=ffmpeg,
            ffprobe=ffprobe,
            scratch=(work_dir or part_dst.parent) / "quality",
            opts=quality_opts,
            csv_path=quality_csv,
            log=lambda msg: logger.info("[QUALITY] %s | %s", src.name, msg),
        )
        if q["status"] == "FAIL":
            logger.error("[FAIL] quality sample | %s | %s", src, q["detail"])
            file_logger.error("QUALITY SAMPLE FAILED | %s", q["detail"])
            safe_unlink(part_dst)
            return "failed"

    # 显式音频计划 (Phase 4C / v0.8.0): 音频与视频是**平行**分支 —— 视频已在
    # 上一步编码完成, 这里只负责把音频域的产物与它组装成最终输出。
    # ⚠️ `1kt.py` **不** import 任何 `core.audio_*` 模块: 音频域的计划解析、
    # 格式策略与编排全部收在 `production.output` 之后, 生产入口只传
    # "源 + 请求"(请求对象对它是**不透明**的)。
    if audio_plan_request is not None:
        audio_ok, audio_applied, _detail = _apply_audio_plan(
            src=src, video=part_dst, video_container="",
            dst=dst,
            work_dir=(work_dir or part_dst.parent) / "audio",
            audio_plan_request=audio_plan_request,
            ffmpeg=ffmpeg, ffprobe=ffprobe,
            logger=logger, file_logger=file_logger,
        )
        if not audio_ok:
            safe_unlink(part_dst)
            return "failed"
        if audio_applied:
            # Composer 已经写出最终文件; 视频中间产物不再需要。
            safe_unlink(part_dst)
            postprobe_and_log(
                src=src, dst=dst, preset=preset, elapsed=elapsed,
                source_summary=source_summary, ffprobe=ffprobe,
                postprobe_csv=postprobe_csv,
                postprobe_stream_csv=postprobe_stream_csv,
                logger=logger, file_logger=file_logger,
            )
            safe_unlink(ffmpeg_log)
            return "done"
        # applied=False = 计划为空 -> 既有路径原样继续 (不做任何改动)。

    # 自动延时补偿 (经典路径): 修正后的音频轨替换拷贝音频
    if channel_sync:
        from core.channel_sync import run_channel_sync
        from preservation.audio_sync import remux_replace_audio

        try:
            res = run_channel_sync(
                source=src,
                ffmpeg=ffmpeg,
                work_dir=(work_dir or part_dst.parent) / "channel_sync",
                streams=prepared.streams,
                opts=channel_sync_opts,
                log=lambda msg: logger.info("[SYNC] %s | %s", src.name, msg),
            )
            file_logger.info(
                "CHANNEL_SYNC | %s | %s",
                res["status"],
                json.dumps(res.get("channels", []), ensure_ascii=False),
            )
            if res["status"] == "applied":
                synced = part_dst.with_name(part_dst.stem + ".synced.mov")
                remux_replace_audio(
                    gpac=gpac, video_src=part_dst,
                    fixed_files=[Path(p) for p in (res.get("audio_files")
                                                   or res["fixed_files"])],
                    dst=synced,
                    log=lambda msg: logger.info("[SYNC] %s", msg),
                )
                # GPAC 输出 mvhd timescale 与源不同: 按实际 timescale 修复
                # tkhd/elst 时长 (否则音频被 elst 截断为 1/3)
                from core.channel_sync import repair_remux_timescale

                repair_remux_timescale(
                    synced, log=lambda msg: logger.info("[SYNC] %s", msg)
                )
                safe_unlink(part_dst)
                os.replace(synced, part_dst)
            elif res["status"] in ("measure_failed", "verify_failed"):
                logger.warning(
                    "[SYNC-SKIP] %s | %s — 原音频照旧",
                    src.name, res["detail"],
                )
        except Exception as exc:
            logger.warning("[SYNC-FAIL] %s | %s — 原音频照旧", src, exc)
            file_logger.exception("CHANNEL SYNC FAILED")

    try:
        place_final(
            gpac=gpac, intermediate=part_dst, dst=dst,
            work_dir=(work_dir or part_dst.parent),
            meta_source=_meta_manifest(work_dir or part_dst.parent),
            log=lambda msg: file_logger.info("CONTAINER | %s", msg),
        )
    except (OSError, RuntimeError) as exc:
        # 交付失败就是失败。这里**不**退化为"改个名算了": 中间产物容器与
        # 目标容器不一致而转换又不可用时, 改名得到的就是"容器名实不符",
        # 正是本次修复要消灭的缺陷, 静默改名只会把它藏起来。
        logger.error("[RENAME-FAIL] %s -> %s | %s", part_dst, dst, exc)
        file_logger.exception("FINAL PLACEMENT FAILED | elapsed=%.3f sec",
                             elapsed)
        return "failed"

    postprobe_and_log(
        src=src, dst=dst, preset=preset, elapsed=elapsed,
        source_summary=source_summary, ffprobe=ffprobe,
        postprobe_csv=postprobe_csv,
        postprobe_stream_csv=postprobe_stream_csv,
        logger=logger, file_logger=file_logger,
    )
    safe_unlink(ffmpeg_log)
    return "done"


def encode_one_sony(
    *,
    src: Path,
    dst: Path,
    prepared: Prepared,
    profile: dict[str, Any],
    preset: str,
    backend,
    engine,
    ffmpeg: Path,
    ffprobe: Path,
    postprobe_csv: Path,
    postprobe_stream_csv: Path,
    gpac: GpacContainerBackend,
    gyroflow: Path | None,
    work_root: Path,
    check_level: str = "basic",
    codec: str = "hevc",
    quality_opts: dict[str, Any] | None = None,
    quality_csv: Path | None = None,
    channel_sync: bool = False,
    channel_sync_opts: dict[str, Any] | None = None,
    logger: logging.Logger,
    file_logger: logging.Logger,
    dry_run: bool,
    decode_plan: Any = None,
    resize: ResizeSpec | None = None,
    progress_cb: Callable[[int, int], None] | None = None,
) -> str:
    """Sony preservation path (rtmd) for ffmpeg software backends
    (x265 / svtav1; --check levels apply like on hardware backends).
    codec="av1" 保留元数据但不恢复 XAVC brand (AV1 不在 XAVC 规范内)。

    ``decode_plan`` supplies the hardware-first decode route for the
    video-only intermediate. Sony is **not** special-cased here: the rtmd
    payload is re-added from the preservation bundle by MP4Box, so it does
    not constrain which decoder produced the video track."""
    import time

    from core.paths import job_id_for, safe_unlink

    source_summary = prepared.summary
    work_dir = work_root / job_id_for(src)
    # AV1 中间文件必须是 MP4 (ffmpeg 9 的 MOV muxer 不接受 AV1;
    # GPAC 对 MP4/MOV 一视同仁, 时间轴保真不受影响)
    encoded_mov = work_dir / "video" / (
        "encoded.mp4" if codec == "av1" else "encoded.mov"
    )

    cmd, effective_params = backend.build_video_command(
        ffmpeg, src, encoded_mov, profile,
        prepared.effective, prepared.src_info,
    )
    if decode_plan is not None:
        from encoders.hwdecode_ffmpeg import apply_decode_plan

        cmd = apply_decode_plan(cmd, decode_plan, src, resize=resize)
        file_logger.info("DECODE_ROUTE | %s", decode_plan.log_line())
    log_encode_header(
        logger=logger, file_logger=file_logger, src=src, preset=preset,
        prepared=prepared, engine=engine,
        effective_params=effective_params, cmd=cmd,
    )
    logger.info("[PRESERVE] Sony rtmd source -> preservation pipeline")
    file_logger.info("PRESERVATION | sony | work_dir=%s", work_dir)

    if dry_run:
        file_logger.info("DRY-RUN | no encode performed.")
        return "dry-run"

    started = time.monotonic()

    def encode_video(source: Path, out_mov: Path) -> None:
        out_mov.parent.mkdir(parents=True, exist_ok=True)
        raw_log = out_mov.with_name(out_mov.name + ".ffmpeg.log")
        rc, _ = run_ffmpeg(
            cmd, raw_log, source_summary["total_frames"], file_logger,
            progress_cb=progress_cb,
        )
        if rc is None:
            raise RuntimeError("video encode interrupted/failed to run")
        if rc != 0:
            raise RuntimeError(f"video encode failed (rc={rc}), see {raw_log}")
        if not out_mov.is_file() or out_mov.stat().st_size <= 0:
            raise RuntimeError("video encode produced no output")
        out_frames, out_fps = count_frames(ffprobe, out_mov)
        src_frames = source_summary["total_frames"]
        if src_frames and out_frames != src_frames:
            raise RuntimeError(
                f"frame count mismatch: source {src_frames} vs "
                f"encoded {out_frames}"
            )
        src_fps = source_summary["avg_frame_rate"]
        if src_fps and out_fps != src_fps:
            raise RuntimeError(
                f"frame rate mismatch: source {src_fps} vs encoded {out_fps}"
            )

    def pipe_log(msg: str) -> None:
        logger.info("[SONY] %s", msg)
        file_logger.info("PIPELINE | %s", msg)

    try:
        if codec == "av1":
            logger.info(
                "[POLICY] %s | AV1 保留管线: rtmd/nrtm/uuid 元数据保留, "
                "不打 XAVC tag (AV1 不在 XAVC 规范内)",
                src.name,
            )
            file_logger.info(
                "POLICY | AV1 Sony preserve: rtmd/nrtm/uuid kept, "
                "XAVC brand NOT restored (AV1 not in XAVC spec)"
            )

        # 自动延时补偿 (Sony): 修正后的音频轨在重建时替代源音轨
        audio_sources = None
        if channel_sync and source_summary["audio_streams"] > 0:
            from core.channel_sync import run_channel_sync

            try:
                res = run_channel_sync(
                    source=src,
                    ffmpeg=ffmpeg,
                    work_dir=work_dir / "channel_sync",
                    streams=prepared.streams,
                    opts=channel_sync_opts,
                    log=lambda msg: logger.info("[SYNC] %s | %s", src.name, msg),
                )
                file_logger.info(
                    "CHANNEL_SYNC | %s | %s",
                    res["status"],
                    json.dumps(res.get("channels", []), ensure_ascii=False),
                )
                if res["status"] == "applied":
                    audio_sources = [Path(p) for p in (
                        res.get("audio_files") or res["fixed_files"]
                    )]
                elif res["status"] in ("measure_failed", "verify_failed"):
                    logger.warning(
                        "[SYNC-SKIP] %s | %s — 原音频照旧",
                        src.name, res["detail"],
                    )
            except Exception as exc:
                logger.warning("[SYNC-FAIL] %s | %s — 原音频照旧", src, exc)
                file_logger.exception("CHANNEL SYNC FAILED")

        report = run_sony_pipeline(
            source=src,
            work_dir=work_dir,
            encode_video=encode_video,
            gpac=gpac,
            ffprobe=ffprobe,
            has_audio=source_summary["audio_streams"] > 0,
            gyroflow=gyroflow,
            # FFmpeg's x265 MOV intermediate carries mvhd timescale 1000;
            # GPAC's -add import therefore quantizes every track duration to
            # 1 ms.  For sources whose timeline is not an integer number of
            # milliseconds (e.g. 450450/60000 = 7.5075 s) this leaves video
            # at +0.5 ms and audio/rtmd at -0.5 ms, failing structural
            # validation.  The stts-based repair is exact and idempotent for
            # software intermediates too, not just hardware ones.
            fix_hw_timing=True,
            check_level=check_level,
            codec=codec,
            encoded_path=encoded_mov,
            ffmpeg=ffmpeg,
            quality_opts=quality_opts,
            quality_csv=quality_csv,
            audio_sources=audio_sources,
            expected_video_size=(
                (resize.width, resize.height) if resize else None),
            log=pipe_log,
        )
    except Exception as exc:
        logger.error("[FAIL] preservation pipeline | %s | %s", src, exc)
        file_logger.exception("PRESERVATION PIPELINE FAILED")
        return "failed"

    elapsed = time.monotonic() - started
    gyro = report.get("gyroflow")
    if not report.get("structural_success"):
        logger.error(
            "[FAIL] structural preservation failed | %s | missing=%s "
            "modified=%s",
            src, report.get("critical_missing"),
            report.get("critical_modified"),
        )
        file_logger.error(
            "STRUCTURAL VALIDATION FAILED | missing=%s | modified=%s",
            report.get("critical_missing"),
            report.get("critical_modified"),
        )
        return "failed"
    # Only a real FAIL blocks delivery. `SKIPPED` means the consumer-side
    # check did not run (Gyroflow absent, or check=basic) — a coverage
    # gap, not a defect in this file. It is surfaced in the preserve log
    # and in report["gyroflow"], so it cannot pass unnoticed.
    if gyro is not None and gyro.get("status") == "FAIL":
        logger.error("[FAIL] Gyroflow consumer validation | %s | %s",
                     src, gyro.get("detail"))
        file_logger.error("GYROFLOW VALIDATION FAILED | %s", gyro.get("detail"))
        return "failed"

    dst.parent.mkdir(parents=True, exist_ok=True)
    final = work_dir / "final" / "output.mov"
    # 保留管线的工作容器恒为 MOV; 最终容器跟随源 (见 place_final)。
    # 校验已经在上面的 run_sony_pipeline 内完成, 但**校验跑在校验对象还是
    # MOV 的时候** —— 这一步会逐轨重建容器, 而逐轨重建会丢文件级 meta
    # (nrtm), 消费端 (Gyroflow) 因此读不到 rtmd 轨。meta_source 就是让它
    # 在重封装后把 meta 与 tref/cdsc 补回来并断言。
    try:
        place_final(
            gpac=gpac, intermediate=final, dst=dst, work_dir=work_dir,
            meta_source=_meta_manifest(work_dir),
            log=lambda msg: file_logger.info("CONTAINER | %s", msg),
        )
    except (OSError, RuntimeError) as exc:
        logger.error("[RENAME-FAIL] %s -> %s | %s", final, dst, exc)
        file_logger.exception("RENAME FAILED | elapsed=%.3f sec", elapsed)
        return "failed"

    s = report["summary"]
    logger.info(
        "[PRESERVE-OK] %s | PRESERVED=%d MODIFIED=%d MISSING=%d | "
        "gyroflow=%s",
        src.name, s["PRESERVED"], s["MODIFIED"], s["MISSING"],
        gyro.get("status") if gyro else "not-run",
    )
    file_logger.info(
        "PRESERVATION_REPORT | %s",
        json.dumps(
            {
                "summary": s,
                "structural_success": report["structural_success"],
                "gyroflow": gyro,
                "report": str(work_dir / "report.json"),
            },
            ensure_ascii=False,
        ),
    )
    postprobe_and_log(
        src=src, dst=dst, preset=preset, elapsed=elapsed,
        source_summary=source_summary, ffprobe=ffprobe,
        postprobe_csv=postprobe_csv,
        postprobe_stream_csv=postprobe_stream_csv,
        logger=logger, file_logger=file_logger,
    )
    return "done"


def encode_one_dji_x265(
    *,
    src: Path,
    dst: Path,
    prepared: Prepared,
    profile: dict[str, Any],
    preset: str,
    backend,
    engine,
    ffmpeg: Path,
    ffprobe: Path,
    postprobe_csv: Path,
    postprobe_stream_csv: Path,
    gpac: GpacContainerBackend,
    gyroflow: Path | None,
    work_root: Path,
    check_level: str = "basic",
    video_entry: str = "hvc1",
    quality_opts: dict[str, Any] | None = None,
    quality_csv: Path | None = None,
    channel_sync: bool = False,
    channel_sync_opts: dict[str, Any] | None = None,
    logger: logging.Logger,
    file_logger: logging.Logger,
    dry_run: bool,
    decode_plan: Any = None,
    resize: ResizeSpec | None = None,
    progress_cb: Callable[[int, int], None] | None = None,
) -> str:
    """DJI preservation path for ffmpeg software backends (x265/svtav1).

    Video-only encode (video intermediate is an FFmpeg MOV; its 1000 Hz
    movie timescale makes GPAC quantize imported track durations to 1 ms,
    so stts-based duration repair is enabled just like the hardware path)
    + shared GPAC rebuild (djmd/dbgi/tmcd native copies) + dji check.
    video_entry: "hvc1" (HEVC) / "av01" (AV1).

    ``decode_plan`` supplies the hardware-first decode route; the djmd/dbgi/
    tmcd payloads are native track copies in the rebuild step, so they do not
    constrain the decoder choice."""
    import time

    from core.paths import job_id_for, safe_unlink
    from preservation import dji

    source_summary = prepared.summary
    work_dir = work_root / job_id_for(src)
    # AV1 中间文件必须是 MP4 (ffmpeg 9 的 MOV muxer 不接受 AV1)
    encoded_mov = work_dir / "video" / (
        "encoded.mp4" if video_entry == "av01" else "encoded.mov"
    )

    cmd, effective_params = backend.build_video_command(
        ffmpeg, src, encoded_mov, profile,
        prepared.effective, prepared.src_info,
    )
    if decode_plan is not None:
        from encoders.hwdecode_ffmpeg import apply_decode_plan

        cmd = apply_decode_plan(cmd, decode_plan, src, resize=resize)
        file_logger.info("DECODE_ROUTE | %s", decode_plan.log_line())
    log_encode_header(
        logger=logger, file_logger=file_logger, src=src, preset=preset,
        prepared=prepared, engine=engine,
        effective_params=effective_params, cmd=cmd,
    )
    file_logger.info(
        "POLICY | DJI source (djmd): %s 保留管线 "
        "(视频重编码 + djmd/dbgi/tmcd 原生保留)",
        backend.name,
    )
    logger.info(
        "[POLICY] %s | DJI: %s 保留管线, djmd/dbgi/tmcd 原生保留",
        src.name, backend.name,
    )

    if dry_run:
        file_logger.info("DRY-RUN | no encode performed.")
        return "dry-run"

    started = time.monotonic()

    def pipe_log(msg: str) -> None:
        logger.info("[DJI] %s", msg)
        file_logger.info("DJI_PIPELINE | %s", msg)

    try:
        encoded_mov.parent.mkdir(parents=True, exist_ok=True)
        raw_log = encoded_mov.with_name(encoded_mov.name + ".ffmpeg.log")
        rc, _ = run_ffmpeg(
            cmd, raw_log, source_summary["total_frames"], file_logger,
            progress_cb=progress_cb,
        )
        if rc is None or rc != 0:
            raise RuntimeError(f"video encode failed (rc={rc})")
        if not encoded_mov.is_file() or encoded_mov.stat().st_size <= 0:
            raise RuntimeError("video encode produced no output")
        out_frames, out_fps = count_frames(ffprobe, encoded_mov)
        src_frames = source_summary["total_frames"]
        if src_frames and out_frames != src_frames:
            raise RuntimeError(
                f"frame count mismatch: source {src_frames} vs "
                f"encoded {out_frames}"
            )
        pipe_log(f"video ready: {encoded_mov}")

        # 自动延时补偿 (DJI): 修正后的音频轨在重建时替代源音轨
        audio_sources = None
        if channel_sync and source_summary["audio_streams"] > 0:
            from core.channel_sync import run_channel_sync

            try:
                res = run_channel_sync(
                    source=src,
                    ffmpeg=ffmpeg,
                    work_dir=work_dir / "channel_sync",
                    streams=prepared.streams,
                    opts=channel_sync_opts,
                    log=lambda msg: logger.info("[SYNC] %s | %s", src.name, msg),
                )
                file_logger.info(
                    "CHANNEL_SYNC | %s | %s",
                    res["status"],
                    json.dumps(res.get("channels", []), ensure_ascii=False),
                )
                if res["status"] == "applied":
                    audio_sources = [Path(p) for p in (
                        res.get("audio_files") or res["fixed_files"]
                    )]
                elif res["status"] in ("measure_failed", "verify_failed"):
                    logger.warning(
                        "[SYNC-SKIP] %s | %s — 原音频照旧",
                        src.name, res["detail"],
                    )
            except Exception as exc:
                logger.warning("[SYNC-FAIL] %s | %s — 原音频照旧", src, exc)
                file_logger.exception("CHANNEL SYNC FAILED")

        report = dji.dji_rebuild(
            original=src,
            encoded_mov=encoded_mov,
            work_dir=work_dir,
            gpac=gpac,
            ffprobe=ffprobe,
            gyroflow=gyroflow,
            vfr=detect_vfr(prepared.src_info),
            level=check_level,
            fix_hw_timing=True,
            video_entry=video_entry,
            ffmpeg=ffmpeg,
            quality_opts=quality_opts,
            quality_csv=quality_csv,
            audio_sources=audio_sources,
            expected_video_size=(
                (resize.width, resize.height) if resize else None),
            log=pipe_log,
        )
    except Exception as exc:
        logger.error("[FAIL] dji x265 pipeline | %s | %s", src, exc)
        file_logger.exception("DJI X265 PIPELINE FAILED")
        return "failed"

    if not report.get("structural_success"):
        logger.error(
            "[FAIL] dji structural preservation failed | %s | "
            "missing=%s modified=%s",
            src, report.get("critical_missing"),
            report.get("critical_modified"),
        )
        file_logger.error(
            "DJI STRUCTURAL VALIDATION FAILED | missing=%s | modified=%s",
            report.get("critical_missing"), report.get("critical_modified"),
        )
        return "failed"

    dst.parent.mkdir(parents=True, exist_ok=True)
    final = work_dir / "final" / "output.mov"
    try:
        place_final(
            gpac=gpac, intermediate=final, dst=dst, work_dir=work_dir,
            log=lambda msg: file_logger.info("CONTAINER | %s", msg),
        )
    except (OSError, RuntimeError) as exc:
        logger.error("[RENAME-FAIL] %s -> %s | %s", final, dst, exc)
        file_logger.exception(
            "RENAME FAILED | elapsed=%.3f sec",
            time.monotonic() - started,
        )
        return "failed"

    elapsed = time.monotonic() - started
    s = report["summary"]
    gyro = report.get("gyroflow")
    logger.info(
        "[PRESERVE-OK] %s | PRESERVED=%d MODIFIED=%d MISSING=%d | "
        "gyroflow=%s | check=%s",
        src.name, s["PRESERVED"], s["MODIFIED"], s["MISSING"],
        gyro.get("status") if gyro else "not-run",
        check_level,
    )
    file_logger.info(
        "DJI_PRESERVATION_REPORT | %s",
        json.dumps(
            {
                "summary": s,
                "structural_success": report["structural_success"],
                "gyroflow": gyro,
                "report": str(work_dir / "report.json"),
            },
            ensure_ascii=False,
        ),
    )
    postprobe_and_log(
        src=src, dst=dst, preset=preset, elapsed=elapsed,
        source_summary=source_summary, ffprobe=ffprobe,
        postprobe_csv=postprobe_csv,
        postprobe_stream_csv=postprobe_stream_csv,
        logger=logger, file_logger=file_logger,
    )
    return "done"


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
