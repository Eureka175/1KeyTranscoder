#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""命令行解析与 CLI 选项合成 (从 1kt.py 拆出)。

`parse_args` 定义完整 CLI 契约; `_build_channel_sync_opts` 统一编码路径与
`--remux --channel-sync` 的 channel-sync 选项来源, 防止两个入口漂移。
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
from production.help_text import (
    FULL_EPILOG,
    FullHelpAction,
    ShortHelpAction,
    apply_english_help,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        add_help=False,
        usage=(
            "1kt.py --input IN --output OUT [options]\n"
            "      1kt.py --input IN --output OUT --remux [--channel-sync]\n"
            "      1kt.py --input IN --output OUT --repair ..."
        ),
        description=(
            "1KeyTranscoder: recursive, resumable archive encoder with "
            "Sony camera-metadata preservation (NVEncC/QSVEncC hardware "
            "backends; x265 as explicit manual option)."
        ),
        epilog=FULL_EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "-h", "--help", action=ShortHelpAction,
        help="Show common options and examples.",
    )
    parser.add_argument(
        "--help-all", action=FullHelpAction,
        help="Show the complete option reference.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=version_string(),
        help="Print version information and exit.",
    )
    parser.add_argument("--input", required=True, help="Input root directory.")
    parser.add_argument("--output", required=True, help="Output root directory.")
    parser.add_argument(
        "--preset",
        type=str.lower,                      # accept UHQ / Hq / hQ / uhq alike
        choices=[p.lower() for p in PRESETS],
        default="hq",
        help="UHQ/HQ/SMALL/SMALLER/FAST (case-insensitive). Default: HQ.",
    )
    parser.add_argument(
        "--encoder",
        type=str.lower,                      # case-insensitive (nvenc/NVENC)
        choices=["x265", "svtav1", "nvenc", "qsv", "nvenc-av1", "qsv-av1"],
        default=None,
        help=(
            "Encoder backend. Default: declared by the config file's "
            "'encoder' field. Hardware paths never fall back to "
            "software encoding. AV1 后端 (svtav1/nvenc-av1/qsv-av1) 对 "
            "Sony 源保留 rtmd/nrtm/uuid 元数据但按策略不打 XAVC tag "
            "(AV1 不在 XAVC 规范内); AV1 统一输出 4:2:0, 4:2:2 源 "
            "WARNING 后降采样。"
        ),
    )
    parser.add_argument(
        "--output-depth",
        type=int,
        choices=[8, 10, 12],
        default=None,
        help=(
            "输出位深覆盖：8/10/12。默认所有输出统一为 10-bit，"
            "不论源文件色深；显式指定时按指定值输出（后端不支持则报错）。"
        ),
    )
    parser.add_argument(
        "--output-chroma",
        type=str.lower,
        choices=["420", "422", "444"],
        default=None,
        help=(
            "输出色度采样覆盖：420/422/444。默认跟随输入色度"
            "（后端不支持时才能力降级到 420）；显式指定时按指定值输出。"
            "mono 输入/输出均不支持。"
        ),
    )
    parser.add_argument("--config", default=None,
                        help="Path to the encoder profile JSON.")
    parser.add_argument(
        "--scaling-config", default=None,
        help="Path to the scaling rules JSON (x265/svtav1 backends).",
    )
    scale_group = parser.add_mutually_exclusive_group()
    scale_group.add_argument(
        "--resize", dest="resize", default=None, metavar="WxH",
        help=(
            "精确输出分辨率 WxH（偶数尺寸，不修正长宽比）。"
            "支持 NVENC/QSV/x265/SVT-AV1；默认不缩放。"
        ),
    )
    scale_group.add_argument(
        "--scale", dest="scale", default=None, type=float, metavar="FACTOR",
        help=(
            "按长边倍率缩放并保持长宽比，例如 0.5 / 2 / 0.25。"
            "支持 NVENC/QSV/x265/SVT-AV1；默认不缩放。"
        ),
    )
    parser.add_argument(
        "--resize-algo",
        default=DEFAULT_RESIZE_ALGO,
        choices=list(RESIZE_ALGOS),
        help=(
            "缩放算法 (默认 lanczos). 仅在给出 --resize 或 --scale 时生效; "
            "bilinear/bicubic/lanczos。"
        ),
    )
    parser.add_argument("--tool-nvencc", default=None,
                        help="Explicit NVEncC64.exe path.")
    parser.add_argument("--tool-qsvencc", default=None,
                        help="Explicit QSVEncC64.exe path.")
    parser.add_argument("--ffmpeg", default=None, help="Explicit ffmpeg.exe path.")
    parser.add_argument("--ffprobe", default=None, help="Explicit ffprobe.exe path.")
    parser.add_argument(
        "--gpac-dir", default=None,
        help="GPAC installation directory (default: C:\\Program Files\\GPAC).",
    )
    parser.add_argument("--gyroflow", default=None,
                        help="Explicit Gyroflow.exe path.")
    parser.add_argument(
        "--channel-sync",
        action="store_true",
        help=(
            "自动延时补偿 (P1): 对多流单声道 PCM 布局 (无线麦 CH1/CH2 + 有线 "
            "CH3/CH4, 48k/96k, 44.1k 显式拒绝) 逐文件 GCC-PHAT 测量各通道相对"
            "锚点 (候选回退 CH3>CH4>CH1>CH2) 的固定观测时差并做纯整数样本"
            "移位 (尾部补零保全长); 空轨/低置信/非恒定/超窗轨 untouched, "
            "不阻止其它健康轨同步 (轨道级部分成功); 质量门不过或复检超差"
            "时该轨原样 + 警告。2ch/1ch 布局默认不做对齐; 不做漂移 resample"
            "与分数 sinc。依赖 numpy/scipy (可选)。"
            "配合 --remux 时：先测量/对齐音频，再用修正后的音轨无损重建容器"
            "（不再需要旧的 --channel-sync-transparent）。"
        ),
    )
    parser.add_argument(
        "--channel-sync-tv",
        action="store_true",
        default=None,
        help=(
            "**逐窗时变**延时补偿 (P4.6, 显式 opt-in, 默认关闭). 与 "
            "--channel-sync 的固定延迟不同, 它按计划窗 (默认 30 s 窗 / 10 s "
            "跳, P3 已冻结的生产几何) 逐窗施加不同移位, 因此能跟随真实漂移。"
            "**启用时必须同时给出 --channel-sync-tv-policy 与 "
            "--channel-sync-tv-coordinate**: 这两项对应两个尚未冻结的产品"
            "决策 (D2 gap policy / D5 coordinate contract), 缺任何一个都会"
            "**拒绝执行**并保持原音频不动 —— 不会替你选一个实现默认值, 也"
            "不会静默退回固定延迟。每轨的逐窗状态 (TRUSTED / UNRESOLVED_GAP "
            "/ REENTRY) 与拒绝理由写进报告。"
        ),
    )
    parser.add_argument(
        "--channel-sync-tv-policy",
        default=None,
        choices=["hold", "no_correction_gap", "explicit_state", "linear",
                 "next"],
        help=(
            "D2 gap policy (必需, 无默认). 决定**缺口窗**的移位怎么来: "
            "hold=前向携带最后一个可信值; no_correction_gap=缺口内为 0; "
            "explicit_state=与 hold 同移位, 状态为一等输出; "
            "linear=缺口两侧线性插值 (离线); next=用下一个可信值 (离线)。"
            "研究策略 'current' **不在可选列表内**: 它把没有测量的窗报告为 "
            "TRUSTED (P3.7/P4.5 实测 195 个窗), 不得进入生产路径。"
        ),
    )
    parser.add_argument(
        "--channel-sync-tv-coordinate",
        default=None,
        choices=["latest-start", "nearest-centre"],
        help=(
            "D5 coordinate contract (必需, 无默认). 决定**哪个窗拥有一个"
            "样本**: latest-start = 起点不晚于该样本的最晚窗 (P1/P3 历史"
            "合同); nearest-centre = 中心最近的窗。两者在真实素材上**不等价**"
            "(C1305 值一致率约 56.9%%, C1306 约 36.4%%), 因此必须由调用方"
            "指定, 不能由实现替你决定。"
        ),
    )
    parser.add_argument(
        "--channel-sync-accurate",
        action="store_true",
        default=None,
        help=(
            "精确模式 (v0.8.7, 显式 opt-in, **默认关闭**). 把\"最小修正幅度\""
            "从 5 样本降到 1 样本并放弃毫米带, 于是 2~5 样本的小偏移也会被修。"
            "每一级都必须由**施加后的独立复检残差**验收: 残差 ≤1 样本才按 1 "
            "样本粒度采纳; 做不到就退到 2 样本 (放弃 |shift|==2 的轨); 再做不到"
            "就退回常规 5 样本门并打 WARNING。判据是量出来的, 不是猜的。"
            "报告里会多一个 `accurate` 块, 逐轨写明候选/采纳/放弃与原因。"
            "代价: 小偏移轨要多一次移位+复检; 长片上可忽略。"
        ),
    )
    parser.add_argument(
        "--channel-sync-groups",
        action="store_true",
        default=None,
        help=(
            "分组锚点 (P4.12, 显式 opt-in, **默认关闭**). 单锚点模型隐含"
            "\"四条轨录同一个声场\"这个前提; 真实 4 声道素材里 CH1/CH2 与 "
            "CH3/CH4 常常是两支互不相干的麦克风, 此时锚点选中的那一组能被修, "
            "另一组没有任何修正机会。启用后先按\"相关峰/噪声底\"把健康轨分成"
            "互不相关的组, 未被锚点覆盖的组各用自己的组内锚点再测一次。"
            "**只做加法**: 只有判成 untouched 的轨才可能被改判, 已定的修正"
            "不会丢失、也不会改值 (实测全语料 226 文件: 新增 3 / 丢失 0 / 改值 0)。"
            "代价: 每个动作组多一次完整测量, 80 min 长片实测 +30%%~+84%%。"
        ),
    )
    parser.add_argument(
        "--channel-sync-group-threshold",
        default=None,
        type=float,
        help=(
            "分组锚点的相关强度门 (默认 1.3, 相关峰/噪声底中位数). 1.0 附近是"
            "\"与随机不可分\"的分界 (估计器自身的 success 判据是 2.0x)。实测"
            "组内中位 2.96 / 跨组 0.90; 阈值 1.2~1.5 之间没有片段丢失动作, "
            "1.2 起有过度合并的迹象。仅在 --channel-sync-groups 生效时有意义。"
        ),
    )
    parser.add_argument(
        "--audio-plan",
        default=None,
        help=(
            "显式音频输出计划 (JSON 文件). **默认不启用**: 不指定时音频"
            "完全按既有路径处理 (-map 0 + -c:a copy). 计划文件用既有声道"
            "身份 (\"<source>:s<stream>:c<channel>\") 表达选择/排除/排序, "
            "可选的 encode 块选择输出编码 (aac / opus / pcm / flac; 缺省时"
            "按输入格式继承, PCM 输入默认输出 PCM). 另有四个可选块: "
            "alignment=\"auto|enabled|disabled\" (PCM 默认允许对齐, "
            "compressed 默认原样保留, 显式要求时会 decode->PCM->对齐->重编码"
            "并给出 warning), sync.reference (对齐的参考声道, 必须显式指定, "
            "从不自动猜), mapping={mode,group_size} (外挂音频的输出流结构), "
            "external={} (发现并纳入同目录下与视频同名的外挂音频). 选择为空"
            "且无以上意图时该文件等于不启用 (走既有路径). 仅经典软件路径 "
            "(x265 / svtav1) 支持; 硬件后端与 Sony/DJI 保留管线会明确报错, "
            "不会静默忽略."
        ),
    )
    parser.add_argument(
        "--check",
        type=str.lower,                      # case-insensitive (Basic/FULL)
        choices=["basic", "advanced", "full"],
        default="basic",
        help=(
            "编码后验证强度. basic(默认)=仅必要核心元数据; "
            "advanced=完整结构校验+Gyroflow; full=advanced+详细自检"
            "(64项, 先探测 Gyroflow 安装, 未安装则提示并跳过消费端对比)."
            " Sony 与 DJI 路径均生效: DJI basic=轨道清单+载荷sha256; "
            "advanced=+Gyroflow 逐帧四元数; full=+逐轨时基/时长/"
            "载荷首尾字节/流级事实."
        ),
    )
    parser.add_argument(
        "--jobs",
        default="auto",
        help=(
            "同一后端的工作调度: auto(默认, 按实测吞吐在波次间调整并发, "
            "不写死预算表) | 1(单线程, 确定性) | N(固定并发). "
            "并发上限取 min(32, 2×CPU 核数): 更大的值不会更快, 只会让 "
            "x265 线程与文件并发过度订阅."
        ),
    )
    parser.add_argument(
        "--experimental-multihw",
        action="store_true",
        help=(
            "实验性功能: NVENC+QSV 多硬件后端并行 (无需再指定 --encoder; "
            "两个后端自动探测, 只有一个可用时退化为单后端并告警). "
            "启用即声明: 无法保证视频编码质量一致性."
        ),
    )
    parser.add_argument(
        "--async-pipeline",
        action="store_true",
        help=(
            "实验性: 每文件把音频 channel-sync 与视频编码并行执行 "
            "(音频只读源文件, 不依赖视频产物). 需要 channel-sync 开启; "
            "音频阶段进程级串行 (channel_sync 自带估计进程池). "
            "当前仅硬件后端生效. 输出与串行路径一致."
        ),
    )
    parser.add_argument(
        "--async-integrity",
        dest="async_integrity",
        action="store_true",
        default=True,
        help=(
            "硬件解码完整性校验默认异步: 校验不占用 --jobs 编码槽位, "
            "校验线程通过队列 1 串行执行; 所有硬件保留/普通路径生效. "
            "仅在磁盘不足时阻塞下一文件编码. 可用 --no-async-integrity "
            "退回同步校验."
        ),
    )
    parser.add_argument(
        "--no-async-integrity",
        dest="async_integrity",
        action="store_false",
        help="关闭异步完整性校验 (退回原同步路径).",
    )
    parser.add_argument(
        "--gpu-align",
        choices=["off", "fp32", "fp64"],
        default=None,
        help=(
            "音频对齐 GPU 后端 (窗级 coarse CC + residual seed). "
            "默认 fp32 (CUDA 可用时); fp64=对照/保守; off=强制 CPU. "
            "也可用 KTS_GPU_ALIGN=fp32|fp64|0 覆盖."
        ),
    )
    parser.add_argument(
        "--log-level",
        type=str.lower,
        choices=["error", "warn", "info", "debug"],
        default="info",
        help=(
            "日志文件详细度 (大小写不敏感). error=只写 error.log; "
            "warn=+warn.log; info(默认)=+total.log; debug=+debug.log "
            "(含完整命令行/阶段耗时/逐阶段内存). "
            "error.log 与 warn.log 始终写入, 与级别无关."
        ),
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="控制台输出 DEBUG 级日志 (文件级别仍由 --log-level 决定).",
    )
    parser.add_argument(
        "--fresh-log",
        action="store_true",
        help=(
            "启动时清空 total.log / debug.log (默认追加, 便于跨批次排查). "
            "error.log 与 warn.log 始终追加, 不受影响."
        ),
    )
    parser.add_argument(
        "--no-metadata",
        action="store_true",
        help=(
            "不保留相机厂商元数据 (Sony rtmd/nrtm/uuid, DJI djmd/dbgi/tmcd). "
            "**这是元数据保留策略, 不是解码开关**: 硬件优先解码对普通模式与 "
            "本模式一视同仁. 启用后 Sony/DJI 走普通转码路径 (容器级重建被"
            "跳过), 但输出有效性、音视频流完整性、帧数与失败检测**一项都"
            "不减** —— 进程失败、产物缺失/损坏、不支持的输入都不会被当成"
            "成功. 音频轨与 channel-sync 行为不变."
        ),
    )
    parser.add_argument(
        "--preserve-metadata",
        action="store_true",
        help=(
            "强制保留相机厂商元数据. 默认策略下 DJI **除 Action 系列外** "
            "(Pocket / 无人机) 不保留 metadata (走普通转码路径); 本开关可"
            "覆盖该默认策略, 让 Pocket/无人机也走 DJI 保留管线. "
            "与 --no-metadata 同时给出时以后者为准 (显式关闭优先)."
        ),
    )
    parser.add_argument(
        "--dji-join",
        action="store_true",
        default=False,
        help=(
            "DJI Action 分段录制无损连接 (**默认关闭**). 相机录到约 16 GB 时"
            "会切出新文件 (DJI_YYYYMMDDHHMMSS_NNNN_D.MP4); 本开关先检测连续"
            "分段, 用 MP4Box 按轨道无损连接成一条完整素材 (保留 djmd/dbgi/"
            "tmcd 数据轨), 再交给普通编码管线. 不修改源文件; 连接结果放在 "
            "--output 下的 .dji_join_work_* 暂存树, 成功后自动删除"
            " (失败/--dji-join-keep-temp 时保留). 与 --repair / --retry-list "
            "不兼容; 配合 --remux 时先连接分段再做无损容器重建 (可叠加 "
            "--channel-sync). 配合 --dry-run 时只检测并"
            "报告分组, 不连接也不编码. 与 --no-metadata 同用时仍会连接分段, "
            "但按普通转码路径跳过元数据保留 (显式关闭优先)."
        ),
    )
    parser.add_argument(
        "--dji-join-keep-temp",
        action="store_true",
        default=False,
        help=(
            "仅配合 --dji-join: 成功后也保留 .dji_join_work_* 暂存树"
            " (排查/复用连接结果用). 默认成功后删除."
        ),
    )
    parser.add_argument(
        "--headless",
        action="store_true",
        help="无人值守: 不弹进度看板窗口, 全部信息落日志.",
    )
    parser.add_argument(
        "--retry-list",
        default=None,
        help=(
            "载入 failed_files.json (或路径清单) 作为输入集, 配合 "
            "--encoder 指定重跑后端 (如 x265)."
        ),
    )
    parser.add_argument(
        "--keep-work", action="store_true",
        help=(
            "成功后保留 .1ktwork 工作目录 (转码/remux 通用; 默认删除). "
            "remux 下会保留 channel_sync JSON/音频中间文件与 validate 目录."
        ),
    )
    parser.add_argument(
        "--no-downgrade", action="store_true",
        help="禁止编码格式降级: 能力不满足则跳过文件, 运行时失败不重试.",
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Probe and print commands without encoding.",
    )
    # ---- 归档修复模式 (2026-10-26 合入主程序) ---------------------------
    # 为什么放进 1kt.py: 批处理链只需要调用一个程序 (转码 / 修复同入口),
    # 修复能力不再是一个只能手工跑的旁路脚本。修复不重新编码视频。
    parser.add_argument(
        "--remux", action="store_true",
        help=(
            "无损 remux 模式（不编码）：Sony XAVC 重写容器，去掉相机按 128MB "
            "录制 chunk 分配但未使用的尾部空间；视频/PCM/rtmd 原样复制，保留 "
            "nrtm/Lens profile/uuid/tref 与 XAVC brand（容器恢复走 fast_restore，"
            "单趟字节级重建）。"
            "DJI（含 --dji-join 连接后的分段与未分组单文件）做同样无损容器"
            "重建（保留 djmd/dbgi/tmcd），校验等级跟随 --check。"
            "加 --channel-sync 时：先做音频延时补偿，用修正后的音轨替换源音轨"
            "（布局不满足时自动 no-op，原音频照常 remux）；非 Sony/DJI 的 "
            "MP4/MOV 走 generic 分支（仅此组合启用，--no-metadata 对它忽略）。"
            "输出目录会复制 XML 边车。"
        ),
    )
    parser.add_argument(
        "--repair", action="store_true",
        help="归档修复模式: 把 --input 下已产出 (转码后) 的成品一键修到 "
             "--output 暂存目录, 不重新编码。修音频偏移/元数据位置/容器规范, "
             "成品上重新测量验收; 失败文件自动用精确模式重试。",
    )
    parser.add_argument(
        "--repair-dirs", default="", metavar="REGEX",
        help="修复模式: 只遍历 --input 下**一级子目录名完全匹配**该正则的"
             "目录, 例如 ^\\d{8}$ (整盘输入时必用)。",
    )
    parser.add_argument(
        "--repair-json", default="",
        help="修复模式: 报告输出目录 (默认写到 --output 里)。",
    )
    parser.add_argument(
        "--repair-scratch", default="",
        help="修复模式: 临时目录 (默认 --output 下的 _scratch)。",
    )
    parser.add_argument(
        "--repair-resume", action="store_true",
        help="修复模式: 断点续跑 (读 --output/_progress.jsonl, 跳过已完成"
             "且成品存在的文件)。",
    )
    parser.add_argument(
        "--repair-retry-failed", type=int, default=1, metavar="N",
        help="修复模式: 失败文件用精确模式自动重试的轮数 (默认 1, 0=关)。",
    )
    parser.add_argument(
        "--repair-limit", type=int, default=0,
        help="修复模式: 最多处理 N 个文件 (调试/冒烟用)。",
    )
    parser.add_argument(
        "--repair-fix-layout", action="store_true",
        help="修复模式: 额外恢复 moov-first 布局 (MP4Box -inter, 较慢)。",
    )
    parser.add_argument(
        "--repair-no-container-fix", action="store_true",
        help="修复模式: 只修音频/元数据, 不做容器级修复。",
    )
    parser.add_argument(
        "--repair-no-groups", action="store_true",
        help="修复模式: 关闭分组锚点 (默认跟随生产 start.bat GROUPS=1)。",
    )
    parser.add_argument(
        "--repair-accurate", action="store_true",
        help="修复模式: 打开精确模式 (1→2→5 样本分级)。",
    )
    parser.add_argument(
        "--repair-opt", action="append", default=[], metavar="K=V",
        help="修复模式: 透传 channel-sync 选项覆盖, 可重复 "
             "(例如 --repair-opt verify_max_rel=0.2)。",
    )
    apply_english_help(parser)
    return parser.parse_args()


def _repair_jobs(value: Any) -> int:
    """把 1kt.py 的 --jobs (auto/N) 归一成修复模式的文件级并发数。"""
    text = str(value if value is not None else "auto").strip().lower()
    if text in ("", "auto"):
        return min(8, max(1, (os.cpu_count() or 2) // 2))
    try:
        return max(1, int(text))
    except ValueError:
        raise SystemExit(f"--jobs 需要 auto 或正整数: {value!r}")


def _apply_time_varying_cli(
    args: argparse.Namespace,
    opts: dict[str, Any] | None,
) -> dict[str, Any] | None:
    """把 `--channel-sync-tv*` 三个开关覆写到 channel-sync 选项上。

    经典编码入口 (`main`) 与 `--remux --channel-sync` 是两条独立的调用链,
    各自加载 config 并各自读 CLI, 所以这层覆盖必须**共用同一个函数**
    (`_build_channel_sync_opts` 统一调用它)。它曾经只写在 `main` 里, 结果是
    旧的透明批量入口把三个开关**静默丢弃**, 连"缺 policy/coordinate 就拒绝"
    的契约都不会触发。一个不生效的开关比一个会拒绝的开关更糟, 因为用户以为
    时变已经开了。

    只覆写调用方**真的给了值**的键 (None = 没说), 与 config / 生产工作点的
    优先级保持一致; 一个没设置的 config 键不会把调用方的值擦掉。
    """
    tv = getattr(args, "channel_sync_tv", None)
    policy = getattr(args, "channel_sync_tv_policy", None)
    coordinate = getattr(args, "channel_sync_tv_coordinate", None)
    if tv is None and policy is None and coordinate is None:
        return opts
    out = dict(opts or {})
    if tv is not None:
        out["time_varying"] = bool(tv)
    if policy is not None:
        out["tv_policy"] = str(policy)
    if coordinate is not None:
        out["tv_coordinate"] = str(coordinate)
    return out


def _build_channel_sync_opts(
    args: argparse.Namespace,
    script_dir: Path | None = None,
    *,
    config: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    """Assemble channel-sync options from config block + CLI overrides.

    Shared by the encode path (`main`) and `--remux --channel-sync` so the
    two entries cannot drift: the old transparent batch entry had its own
    copy of this logic and silently lost `--channel-sync-tv*` for a while
    (see `_apply_time_varying_cli`).
    """
    from core.channel_sync import production_opts

    if config is None:
        try:
            config_path = resolve_config_file(
                script_dir, getattr(args, "config", None), "x265.json")
            config = load_json_file(config_path)
        except Exception:                          # noqa: BLE001
            config = None
    opts = production_opts(
        config.get("channel_sync") if isinstance(config, dict) else None)
    grp = getattr(args, "channel_sync_groups", None)
    thr = getattr(args, "channel_sync_group_threshold", None)
    if grp is not None or thr is not None:
        opts = dict(opts or {})
        if grp is not None:
            opts["group_anchor_enabled"] = bool(grp)
        if thr is not None:
            opts["group_snr_threshold"] = float(thr)
    acc = getattr(args, "channel_sync_accurate", None)
    if acc is not None:
        opts = dict(opts or {})
        opts["channel_sync_accurate"] = bool(acc)
    return _apply_time_varying_cli(args, opts)
