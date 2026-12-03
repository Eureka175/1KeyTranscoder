# docs/ — 文档分类索引

> **我要找什么？** → 先看下面这张表。

| 我想… | 去哪里 |
|---|---|
| **搞清楚代码到底怎么跑**（端到端数据流） | [`design/architecture.md`](design/architecture.md) ★ 新维护者从这里开始 |
| 看**当前该怎么用**这个工具 | 根 [`../README.md`](../README.md) |
| 看**评估汇总与决策记录** | [[`FINAL_REPORT.md`](FINAL_REPORT.md)](FINAL_REPORT.md)（注意其头部状态横幅） |
| 看 **4K 编码器全矩阵实测（硬件 / x265 / SVT-AV1，2026-11-16）** | [`evaluation/4k-encoder-eval-2026-11-16/README.md`](evaluation/4k-encoder-eval-2026-11-16/README.md) ★ 报告/指标/图表/校验和 |
| 查**某后端为什么这样选、参数怎么定的** | [`evaluation/`](evaluation/)（先看该目录索引表里的"状态"列） |
| 查**某个子系统的设计**（硬件后端 / channel-sync / 4:2:2） | [`design/`](design/) |
| 搞清楚 **x265 四个档位为什么这样设计**（生产目标 / 计算剪枝 / NVENC 锚点） | [`x265-profile-design.md`](x265-profile-design.md) ★ 档位设计方法论 |
| 看**硬件解码 integration 的测试矩阵与最终判定** | [`hardware-decode/`](hardware-decode/) ★ 主交付物是 [`integration-test-matrix.md`](hardware-decode/integration-test-matrix.md) |
| 找**厂商官方文档 / 上游源码 / GPU 能力探测** | [`reference/README.md`](reference/README.md) |
| 查**已封存的历史调查**（硬件解码 Phase 1 等） | [`../olddocs/docs/`](../olddocs/docs/) ★ **先读 [`../olddocs/README.md`](../olddocs/README.md) 的状态标注** |
| 看**测试素材清单与冻结基线** | [`fixtures/a7m5_channel_sync_fixtures.md`](fixtures/a7m5_channel_sync_fixtures.md) |
| 查**音频声道同步（channel-sync）研究线和当前结论** | [`audio-sync-p3/P3-RESEARCH-OVERVIEW.md`](audio-sync-p3/P3-RESEARCH-OVERVIEW.md) ★ 入口；⚠️ **先读该目录的 `README.md` 状态横幅——它是冻结的历史文档，不是入口** |
| 看**历史代码快照与废弃脚本** | 根 [`../olddocs/README.md`](../olddocs/README.md) |

> **分类规则**：**design** = 项目自身设计/实施文档；**evaluation** = 本项目的
> 评估与调研报告；**reference** = 第三方一手资料存档（按厂商分目）；
> **archive** = 已封存文档，已迁至根目录 [`../olddocs/`](../olddocs/README.md)（唯一归档区）。
> 配置 JSON（`nvenc.json` 等）是运行时配置，不属于文档，v0.9.24 起位于
> `configs/`；辅助脚本（`watchfolder.py` / `archive_repair.py` /
> `dji_join.py`）位于 `scripts/`；`metadata_forensics/` 是取证数据目录，
> `work/` 是实验产物，均不入档。
>
> **v0.9.24 仓库布局整理**：配置 JSON → `configs/`，辅助脚本 → `scripts/`，
> release 构建/校验日志 → `release/logs/`，根目录只剩入口/文档/许可/版本
> 文件。**历史文档（历史 release notes、`audio-sync-p4/`、`plans/` 等）中
> 仍按旧根路径书写的内容按原文保留，不代表当前布局。**
>
> ⚠️ **2026-09 文档审计补注**：本索引与若干评估文档此前存在**事实性错误与
> 过期结论**（目录文件数、默认后端、AV1 路由策略等）。已逐项更正，并在
> 受影响文档头部加了状态横幅，指明"哪几条被推翻、现行依据是哪一份"。
> 原文一律保留，未做删改——历史结论被推翻是研究过程的正常部分。

## 项目文件夹结构（整体架构）

```
F:\1KeyTranscoder\
├── 1kt.py                  薄进程入口（v0.9.24 起只做进程入口 + 退出清理；
│                             实现在 production/，硬件批量逻辑在 core/batch_hw.py）
├── start.bat               双击启动（调用 python scripts\watchfolder.py）
├── VERSION                 版本号唯一来源（当前 0.9.24）
├── README.md / README.zh-CN.md
├── LICENSE                 GNU LGPL v3 正文（本项目许可；GitHub 由它识别）
├── NOTICE                  项目版权 + SPDX: LGPL-3.0-or-later + 文本索引
├── licenses/GPL-3.0.txt    GNU GPL v3 全文（LGPL-3.0 并入引用；不放在
│                             LICENSE/COPYING 名下以免干扰许可识别）
├── .gitignore / .gitattributes
│
├── configs/                ★ 运行时配置（10 个 JSON；v0.9.24 起从根目录迁入）：
│                             x265 + x265_scaling / nvenc + nvenc_av1 /
│                             qsv + qsv_aligned + qsv_av1 / svtav1 + svtav1_scaling /
│                             vce（预留未接）—— 档位/缩放/对齐 profile，非文档
├── scripts/                ★ 辅助入口（3 个 .py + __init__.py；v0.9.24 起迁入）：
│                             watchfolder.py（轮询批处理，转调 1kt.py）/
│                             archive_repair.py（归档修复 CLI；1kt.py --repair 复用）/
│                             dji_join.py（多输入根 / --join-only 包装）
├── core/                   ★ 运行时核心（46 个顶层 .py + gpu_align/ 子包）：config /
│                             probe / postprobe / paths / scaling / source_classifier /
│                             batch_hw / autoselect / workdir / channel_sync /
│                             sync_estimate / mp4_channel_sync / sync_fix / long_take /
│                             audio_models / audio_plan / audio_probe / audio_timeline /
│                             audio_pcm / audio_route / audio_wav / audio_process /
│                             audio_mix / audio_execution / audio_retention /
│                             audio_encode / audio_request / output_compose /
│                             audio_format / audio_external / audio_output_structure /
│                             remux / logging_utils / dashboard / dashboard_ui /
│                             models / versions / version / color
├── encoders/               ★ 编码后端（13 个 .py）：nvencc / qsvencc / x265 /
│                             svtav1 / hwdecode(硬件解码策略) / hwdecode_ffmpeg /
│                             integrity(完整性闸门) / format_policy / resize /
│                             caps / hw(plan_initial_format) / base
├── preservation/           ★ 元数据保留（20 个 .py）：pipeline / sony / dji / gpac /
│                             isobmf / validate / checker / selfcheck / quality /
│                             colour / gyroflow / backends / audio_sync / policy /
│                             fast_restore / transparent_restore / sample_entry /
│                             models / poc_video
├── production/             ★ 跨域编排（7 个 .py）：output（音频产物 + 视频产物 →
│                             最终容器；既不属于音频域也不属于视频域）/
│                             cli（参数定义）/ run（模式分派 + 转码编排）/
│                             encode（编码实现）/ repair_mode / dji_stage
├── tests/                  自动化测试（full_autotest / run_selfcheck / sony_selfcheck）
│                             + selftest/（runner / fixtures / assertions / suites /
│                             reporting，v0.7.1 起的分层测试实现）
│                             + hwdecode/（v0.7.0 硬件解码集成测试矩阵与 harness）
│                             + fixtures/channel_sync（137 段冻结基线 CSV）
├── release/                发布工具：build_release.py / verify_package.py；
│                             release/logs/ 存构建/校验日志（release/ 整体不入包）
│
├── docs/                   📚 文档（见下）
├── tools/                  ⚠️ 自带工具链 —— gitignored，**只有这一份**
│   │                         （详见根 README §依赖 的警告框）
│   ├── ffmpeg.exe / ffprobe.exe      9.0.1 gyan full
│   ├── NVEncC_9.31_x64/              shipped 版（r4047，CUDA 11.8）
│   ├── QSVEncC_8.26_x64/             shipped 版（r4504）
│   ├── GPAC/                         MP4Box 等容器工具
│   └── avhw/                         ★ 硬解研究用的**补丁版**二进制（非 shipped）
│       ├── NVEncC_9.31_avhw/         `9.31 (r1)` CUDA 13.1
│       │                             sha256 dcf6d7a63143c777…7c8be4b
│       └── QSVEncC_8.26_avhw/        `8.26 (r4504)` 自建
├── testsets/               测试素材（1063 文件 / 97.5 GB）—— gitignored
├── work/                   实验产物与阶段证据（gitignored）
├── dist/                   发布产物：v0.6.1 zip + sha256 + manifest（0.54 GB）
├── olddocs/                历史代码快照与废弃脚本（详见 olddocs/README.md）
├── metadata_forensics/     取证数据（18 文件 / 2.7 MB，被 design 文档引用）
└── logs/                   运行时日志输出（gitignored）
```

> 各目录文件数按**顶层 `.py` 文件**计（2026-11-25 v0.9.24 实测）。此前版本标注的
> 54/24/46 与实际不符，已更正。**端到端管线与实际模块职责见
> [`design/architecture.md`](design/architecture.md)。**

### 是否进入正式发布包（`release/build_release.py` allowlist）

| 目录 / 文件 | 入包 | 说明 |
|---|---|---|
| `1kt.py` `start.bat` `README.md` `README.zh-CN.md` `LICENSE` `NOTICE` `licenses/GPL-3.0.txt` `VERSION` | ✅ | 必需条目（缺失即拒绝构建） |
| `scripts/` | ✅ | 顶层辅助入口：`watchfolder.py` / `archive_repair.py` / `dji_join.py` + `__init__.py`（`TOP_FILES` 逐文件列入） |
| `configs/` | ✅ | 运行时档位/缩放 profile（`configs/*.json`；v0.9.24 起不再用根目录 `*.json` 通配） |
| `core/` `encoders/` `preservation/` `production/` `tests/` | ✅ | 全部 `.py`（排除 `__pycache__`/.pyc） |
| `tools/`（ffmpeg / NVEncC / QSVEncC / GPAC） | ✅ | **白名单制**：`TOOL_FILES = tools/ffmpeg.exe, tools/ffprobe.exe`；`TOOL_DIRS = tools/NVEncC_9.31_x64, tools/QSVEncC_8.26_x64, tools/GPAC`。**不在白名单的目录一律不入包**——`tools/avhw/`（补丁版研究二进制）因此自动排除 |
| `docs/` `olddocs/` `logs/` `work/` `testsets/` `dist/` `release/` `metadata_forensics/` | ❌ | **明确排除**，见 manifest `excluded_by_design`（`release/logs/` 随 `release/` 一起排除） |

> 即：**文档、实验产物、测试素材、发布工具本身都不进包**，
> 包内只含运行时必需内容 + 自带工具链。改动的具体清单见
> `dist/release-manifest.json` 的 `files`（数量随版本变化）。

## 📁 [design/](design/) — 设计文档（分类：项目设计）

| 文件 | 说明 |
|---|---|
| **[`architecture.md`](design/architecture.md)** | **★ 端到端架构总览（当前版本）**：入口与模式分流（`--repair` / `--remux` / 正常转码）、production 模块拆分、后端解析四级优先级、三级降级梯、三条源管线、保留管线的幂等/续跑、channel-sync、`--check` 三级、必须保持的不变量、逐文件地图。**新维护者从这里开始读。** |
| [`hardware_backend_design.md`](design/hardware_backend_design.md) | 硬件后端（NVEncC/QSVEncC）设计定稿，含踩坑结论（5.x 节）。**§4.5/§9/§10.2/附录 B 部分已被后续代码推翻**（默认后端、已删除的 `--auto-downgrade`、控制台询问），以 [`architecture.md`](design/architecture.md) 为准；§5/§6/§7 实测矩阵仍有效 |
| [`implementation_report.md`](design/implementation_report.md) | 实施报告：降级链与回退路径的故障演练记录（§15 DJI 专线）。**§1/§4/§11 的模块名与开关已过时**；§12–§15 与现行代码一致 |
| [`hevc_422_rext_compatibility.md`](design/hevc_422_rext_compatibility.md) | HEVC 4:2:2 Rext 输出形态、播放兼容矩阵与归档建议 |
| **[`x265-profile-design.md`](x265-profile-design.md)** | **★ x265 档位设计方法论**（设计文档，按约定存放于 `docs/` 根）：为何单个 profile 不够、speed/quality/size 三维约束、UHQ 质量上限与参考基线、HQ 的选择性计算剪枝、FAST 的单位时间压缩效率、SMALL 的存储效率、**FAST ⇄ SMALL 相互校准**、NVENC UHQ 作为**外部现实锚点**、真实 Sony 4K60 10-bit 4:2:0 LongGOP corpus 驱动、边际收益决策逻辑、四个档位的 lineage。**附录 A 逐键抄录 `configs/x265.json` / `configs/x265_scaling.json` 当前值** |
| [`channel_sync_p1.md`](design/channel_sync_p1.md) | **`--channel-sync` P1 设计文档**（algo 2.3.0-p1）：算法、阈值、轨道级降级、fixture 标定、测试矩阵。与 `core/channel_sync.py::DEFAULTS` 逐键一致 |
| ~~`INTEGRATION_REPORT.md`~~ | 已移入归档：见 [`../olddocs/docs/INTEGRATION_REPORT.md`](../olddocs/docs/INTEGRATION_REPORT.md)（⚠️ 部分过期：§A 模块清单已被 [`architecture.md`](design/architecture.md) 取代，§D 时序结论仍有效） |

## 📄 用户文档（分类：项目自身文档）

| 文件 | 说明 |
|---|---|
| [`watchfolder.md`](watchfolder.md) | **watchfolder 设计/配置参考**：external JSON config schema、settle 稳定性检测、per-pass staging、processed/failed 移动语义、失败/中断处理、单实例锁、encode/remux 两种模式、测试与限制。**start.bat 的配置说明也在这里。** |

## 🧪 测试与过程文档（testing/）

| 文件 | 说明 |
|---|---|
| **[`testing/v0.9.24-verification-report.md`](testing/v0.9.24-verification-report.md)** | **v0.9.24 详细测试报告**：测试分层、full selftest、C1305/C1306 全片 remux、120 s 矩阵、连续长跑、真实批次、watchfolder、发布包 smoke、环境性失败与复现命令 |
| **[`testing/v0.9.24-speed-benchmark.md`](testing/v0.9.24-speed-benchmark.md)** | **编码速度基准**：硬解 + GPU 色度/位深转换的 A/B 方法、原始耗时、提升倍率、适用档位与已知限制 |
| **[`testing/v0.9.24-gpu-align-optimization.md`](testing/v0.9.24-gpu-align-optimization.md)** | **长时音频对齐 GPU 优化**：阶段 profiling、提前 long-take 去冗余、C1305 1.88×、C1306 输出 parity |
| **[`testing/v0.9.24-intel-igpu-opencl-hang-20261129.md`](testing/v0.9.24-intel-igpu-opencl-hang-20261129.md)** | **Intel 核显 OpenCL GPU HANG 事故记录**：Arc 140T probe 导致整机冻结；Intel iGPU 路径暂停，CUDA 路径不受影响 |
| **[`testing/v0.9.24-longtest-charts.md`](testing/v0.9.24-longtest-charts.md)** | **长测总体图表**：4K/1080p 速度热图、FAST 排名、批次/幂等/advanced/multihw 汇总 |
| **[`testing/v0.9.24-longtest-20261128.md`](testing/v0.9.24-longtest-20261128.md)** | **2026-11-28 长测结果**：完整 53 文件真实批次、幂等复跑、4K/1080p 编码器速度矩阵、GPU 格式转换、watchfolder soak、全片 advanced Gyroflow |
| [`testing/evidence/README.md`](testing/evidence/README.md) | 可复核的摘要证据（full selftest 汇总、确定性 SHA、verify 日志、批次/发布包记录） |
| [`testing/archive/README.md`](testing/archive/README.md) | 历史原始过程记录（FINAL_REPORT / OPEN_QUESTIONS 原稿） |
| [`testing/legacy-evidence-2026-11/README.md`](testing/legacy-evidence-2026-11/README.md) | 2026-11 历史测试/评估摘要证据（唯一报告、metrics、matrix、chart、精选日志）与 2026-11-28 清理结果 |

## 📄 发布说明（分类：项目自身文档）

| 文件 | 说明 |
|---|---|
| [`release_notes_v0.9.24.2.md`](release_notes_v0.9.24.2.md) | **v0.9.24.2 发布说明（当前 prerelease）**：DJI staging 默认清理；`SMALLER` 五档；NVENC HEVC qvbr / x265 CRF 调整；QSV ICQ vs QVBR 评估归档。 |
| [`release_notes_v0.9.24.1.md`](release_notes_v0.9.24.1.md) | *上一版（v0.9.24.1 · Prerelease patch）*：修复 `--dji-join` 缺少 `import os` 的启动崩溃。✅ **随 tag `v0.9.24.1`** |
| [`release_notes_v0.9.24.md`](release_notes_v0.9.24.md) | **v0.9.24 发布说明**：`--remux` 唯一无损容器入口；`--channel-sync-transparent` 删除并入 `--remux --channel-sync`；generic/DJI 自动识别；Sony 容器恢复统一 fast_restore；根目录 `configs/`/`scripts/` 整理；全片 C1305/C1306 long-take 回归、16 轮连续长跑、确定性复跑与 dev 发布包验证均通过（详见 §7）。✅ **随 tag `v0.9.24`（prerelease）** |
| [`release_notes_v0.9.23.md`](release_notes_v0.9.23.md) | **v0.9.23 发布说明（上一版 · Pre-release）**：`--remux --dji-join` 无损连接+DJI 容器重建（不编码）；remux 校验跟随 `--check` 三档；remux 复用 `--jobs` 调度，校验异步单队列，失败自动重试一次。✅ **随 tag `v0.9.23`（prerelease）** |
| [`release_notes_v0.9.22.md`](release_notes_v0.9.22.md) | *上一版（v0.9.22 · Pre-release）*：硬件完整性校验默认异步、`--no-metadata` 跳过校验、缩放后 `--check full` 按交付尺寸计算 PSNR/SSIM。✅ **已随 tag `v0.9.22`（prerelease）** |
| [`release_notes_v0.9.21.md`](release_notes_v0.9.21.md) | *上一版（v0.9.21 · Pre-release）*：DJI 分段连接渐进式 staging。✅ **本地 tag `v0.9.21`（prerelease）** |
| [`release_notes_v0.9.12.md`](release_notes_v0.9.12.md) | *上一版（v0.9.12 · Pre-release）*：修复无 CUDA 设备时 channel-sync GPU residual 队列死锁，自动回退 CPU。✅ **已随 tag `v0.9.12`（prerelease）** |
| [`release_notes_v0.9.11.md`](release_notes_v0.9.11.md) | *上一版（v0.9.11 · Pre-release）*：QSV `lanczos3`；Sony AVC timescale/stts 修复。✅ **已随 tag `v0.9.11`（prerelease）** |
| [`release_notes_v0.9.10.md`](release_notes_v0.9.10.md) | *上一版（v0.9.10 · Pre-release）*：补全 classic 硬件路径 per-job GC；成功后 `.1ktwork/` 仅保留 `caps/`。✅ **已随 tag `v0.9.10`（prerelease）** |
| [`release_notes_v0.9.9.md`](release_notes_v0.9.9.md) | *上一版（v0.9.9 · Pre-release）*：classic x265/AV1 流策略统一为视频+音频+字幕；修复 AV1 `stts` data 轨导致的路径分叉。✅ **已随 tag `v0.9.9`（prerelease）** |
| [`release_notes_v0.9.8.md`](release_notes_v0.9.8.md) | *上一版（v0.9.8 · Pre-release）*：缩放算法收窄为 bilinear/bicubic/lanczos，全部路径默认 lanczos；初步修复 classic AV1 带 Sony `stts` data 轨的 MP4 写入失败。✅ **已随 tag `v0.9.8`（prerelease）** |
| [`release_notes_v0.9.7.md`](release_notes_v0.9.7.md) | *上一版（v0.9.7 · Pre-release）*：`--resize WxH` 精确分辨率（不修正长宽比）；`--scale FACTOR` 长边倍率并保持长宽比；x265/SVT-AV1 默认硬件解码并在解码路径缩放；README 英文 + 简体中文。✅ **已随 tag `v0.9.7`（prerelease）** |
| [`release_notes_v0.9.6.md`](release_notes_v0.9.6.md) | *上一版（v0.9.6 · Pre-release）*：硬件缩放进入产品，NVENC/QSV 默认 spline36；`--scale WxH` / `--resize-algo`；Sony/DJI 目标尺寸校验；README 英文 + 简体中文。✅ **已随 tag `v0.9.6`（prerelease）** |
| [`release_notes_v0.9.4.md`](release_notes_v0.9.4.md) | *上一版（v0.9.4 · Pre-release）*：GPU 音频对齐默认化、unit pipeline + 并行音频 apply 默认启用、NVENC 动态 maxrate/VBV 跟随 x265、QSV 静态不变、VCE 无入口；硬件缩放仅可行性研究（bilinear 提议）。✅ **已随 tag `v0.9.4`（prerelease）** |
| [`release_notes_v0.9.0.md`](release_notes_v0.9.0.md) | *上一版（v0.9.0 · Pre-release）*：音频对齐与透明重封装性能优化（C1305 689.9 → 204.1 s / -70.4%，C1306 296.3 → 148.0 s / -50.1%，CUDA opt-in 默认关闭；50 GiB 透明模式 12.8 → 9.63 min、写入 -66%），默认路径输出与 v0.8.11 逐位一致。✅ **已随 tag `v0.9.0`（prerelease）** |
| [`release_notes_v0.8.11.md`](release_notes_v0.8.11.md) | *上一版（v0.8.11 · Pre-release）*：默认长镜头音频对齐：默认长镜头音频对齐（reference round-3 `drift_rebuild` + `fine_delay`、stereo 组、极性、多声道 A6）+ **透明模式 50 GiB byte-level fast restore**（一次顺序读写、真实端到端 12.8 min、Sony checker 37/37、7 源矩阵 PASS）+ `--audio-plan` 权限最高与相关修复。✅ **已随 tag `v0.8.11`（prerelease）** |
| [`release_notes_v0.8.8.md`](release_notes_v0.8.8.md) | **v0.8.8 发布说明（历史版本）**：归档修复能力合入主程序（`1kt.py --repair`）、自主批处理（`--repair-dirs`/断点续跑/失败串行重试/总账）、成人品硬闸门（`validate.compare` + 视频载荷 streamhash + 大小）、最新稳定算法默认值（生产工作点 + 分组锚点）。含 669 文件全量实测（0 FAILED）与短时真实编码测试。✅ **已随 tag `v0.8.8`** |
| [`release_notes_next.md`](release_notes_next.md) | **历史设计文档（实现已随 v0.8.8 交付；v0.8.11 发布说明 §4 补录）**：**硬件 Video Encode Backend（NVENC / QSV）接入 `--audio-plan`** —— 视频侧 `VideoHandoff` 单向接手契约、软硬件共用一个音频实现、视频基本流 sha256 与默认路径逐字节一致、`--hw-decode` 仍走硬件、Sony/DJI 逐文件明确拒绝、实测已知限制（nvenc-av1 编码器无法创建）。另含本次新增的用户文档 |
| [`audio_plan.md`](audio_plan.md) | **`--audio-plan` 用户指南（面向使用者）**：一分钟上手、默认行为、各后端支持表、计划文件结构、选择/排除/排序、编码继承与"什么时候不会重编码"、alignment（含压缩音频规则）、mapping（source / independent / grouped）、外挂音频命名与排序规则、硬件后端用法、可直接复制的常见组合、限制与排错。文档里每个 JSON 示例都由回归保证能被真实 schema 解析 |
| [`release_notes_v0.7.1.md`](release_notes_v0.7.1.md) | **v0.7.1 发布说明（音频模型 Phase 1 + Phase 2 + Phase 3A/3B）**：`AudioStream`/`AudioChannel`/`AudioTrack`/`AudioPlan` 数据模型、`AudioSource`/Selection/Channel Mapping/`AudioMapSpec`、**`AudioTimeline`（时长·EOF·offset 唯一权威）/ `AudioPCMReader`（canonical float32）/ `AudioRouter` / `WavExporter` / `AudioMixer`（N→1 + gain + peak/clipping）/ `AudioOutputSpec`**、与 channel-sync 的只读连接、序列化 schema、新增测试矩阵、**默认音频路径 unchanged** 的证据与"未实现"清单。⚠️ **已随 tag `v0.7.1` 冻结**，不再改写 |
| [`release_notes_v0.8.0.md`](release_notes_v0.8.0.md) | **v0.8.0 发布说明（历史版本）**：任意 reference 的音频延迟矫正、Phase 4A 选择性 MP4 音频保留、Phase 4B 音频编码 + 输出编排、Phase 4C 接入生产入口、**Phase 5 格式感知 alignment + 编码继承 + 外挂音频发现与 mapping**。含实测证据（compressed 显式 alignment 的真实 offset 与互相关残差、4/6/8CH × mapping 矩阵、视频基本流 sha256 不变）、新增 reason code 契约与"未实现"清单。✅ **已随 tag `v0.8.0` 冻结**（发布前名为 `release_notes_next.md`） |
| `../docs/hardware-decode/` | **v0.7.0 hardware-decode integration 交付物**（本轮已并入 `main`，`v0.7.0 ∈ ancestors(main)`）：[`README.md`](hardware-decode/README.md) 入口、[`integration-test-matrix.md`](hardware-decode/integration-test-matrix.md) 测试矩阵、[`final-report.md`](hardware-decode/final-report.md) 最终判定、`patches/` 与 `toolchain-provenance.json`。⚠️ 矩阵现分**两道闸门**：production 76 例在已部署二进制上可运行；research 7 例（patched 构建身份/provenance 与 stock-vs-patched 对照）因 `tools/avhw/` 缺失而 **BLOCKED**，**不得记为 PASS** |
| [`plans/hardware-codec-policy-redesign.md`](plans/hardware-codec-policy-redesign.md) | **硬件编解码策略与执行管线重构规划书**（含实施状态与 `SUPERSEDED` 标注）。当前生效架构：`x265`/`svtav1` = FFmpeg 硬解 + FFmpeg 编码；`nvenc`/`qsv` = rigaya 原生读端，**Sony → `--avsw`（预防性）、非 Sony → `--avhw`（完整性闸门保护）**。**不存在** FFmpeg → y4m → rigaya stdin 的生产路径 |
| [plans/v1.0-async-rollout-plan.md](plans/v1.0-async-rollout-plan.md) | **v1.0 异步/调度长期实施计划**：P1 连续补槽、P2 音视频 overlap、A/B 任务、验收门与状态记录。 |
| [plans/long-test-20261118.md](plans/long-test-20261118.md)
| [plans/long-test-20261119.md](plans/long-test-20261119.md) | **2026-11-19 08:00–20:00 全矩阵测试计划**：12:00 前不跑 NVENC；软件 morning + NVENC/QSV 硬件 afternoon + 对齐/分析/归档。 |
 | **2026-11-18 08:00–20:00 长程测试任务书**：12 h 时间表、对齐/硬件/软件矩阵、元数据/容器校验、断点续跑、失败降级与交付物。 |
| [design/gpu_align_arch_state.md](design/gpu_align_arch_state.md) | **GPU 音频对齐架构状态/移交**：分支提交、模块、环境开关、实测汇总、限制与下一步。 |
| [design/gpu_frame_batch_report.md](design/gpu_frame_batch_report.md) | 帧级 `estimate_pair` GPU 批处理实验：实现、单对 hybrid 1.2×、完整入口未通过、默认关闭。 |
| [design/gpu_pipeline_v2_architecture.md](design/gpu_pipeline_v2_architecture.md) | **GPU Pipeline v2 新架构**：持久 session、coarse 缓存复用、多 target 合批、双缓冲流水线、GPU 利用率目标 >50%。 |
| [design/gpu_pipeline_v2_progress.md](design/gpu_pipeline_v2_progress.md) | GPU Pipeline v2 进度：P0 指标 + P1 持久 session/coarse 缓存复用，冒烟 GPU active 9%。 |
| [design/gpu_align_architecture.md](design/gpu_align_architecture.md) | **GPU 音频对齐新架构**：`core/gpu_align` 后端/精度策略/窗级与帧级批处理/显存预算/回退/parity 合同。 |
| [design/gpu_align_ws14_report.md](design/gpu_align_ws14_report.md) | **GPU 对齐 FP32/FP64 实测报告**：微基准、C1306/C1305 端到端、精度差与 go/no-go 建议。 |
| [plans/async-pipeline-and-scheduler.md](plans/async-pipeline-and-scheduler.md) | **异步流水线与连续 jobs 调度规划（未实现）**：当前 \--jobs auto\ 是波次调度（波尾空槽），固定 \--jobs N\ 已能连续补槽；建议 Phase 1 连续补槽、Phase 2 同文件 audio/video overlap（音频只依赖源）、Phase 3 metadata/mux stage 流水线；含资源预算、验收与风险。 |
| [`release_notes_v0.7.0.md`](release_notes_v0.7.0.md) | **v0.7.0 发布说明（Hardware Decode integration milestone · Pre-release，历史文档）**：当时的 `--hw-decode off\|auto\|require`（默认 off）、capability routing、integrity gate、fallback 与 reason codes；matrix 83/83 与回归 248/248；含边界声明、已知限制与未完成项（Audio Drift 等）。该开关已在后续版本移除，当前行为见 [`plans/hardware-codec-policy-redesign.md`](plans/hardware-codec-policy-redesign.md) |
| [`release_notes_v0.6.1.md`](release_notes_v0.6.1.md) | **v0.6.1 发布说明**：Channel Sync P1 / AV1 mainline / AV1 色彩保真 / 流式内存修复；含验证矩阵、实测性能与已知限制 |

> 阶段验证报告的正式副本已归档在 `work/docs/` 与 `work/releases/`
> （`work/` 按项目约定不入文档目录、不入发布包）：
> `work/docs/channel_sync/stage12_memory_validation.md`（Stage 1.2 内存修复验证，
> 含 600 s 长程表）、`work/docs/channel_sync/memory_audit.md`（逐阶段内存归因）、
> `work/releases/v0.6.1_release_validation.md`（正式发布验证记录）。

## 📁 归档区 → 已迁至 `olddocs/docs/`

> **本目录不再设 archive/ 子目录。** 项目**唯一归档位置**是根目录
> [`../olddocs/`](../olddocs/README.md)：`olddocs/docs/` 放已归档**文档**，
> `olddocs/backup/` 放历史**代码**快照。这样避免"两处归档区"再次出现。
>
> **归档区不是垃圾场：里面的结论仍然有效、可以引用，只是不再随代码演进更新。**
>
> | 归档内容 | 位置 | 状态提示 |
> |---|---|---|
> | **★ 硬件解码最终交叉结论** | [`../olddocs/docs/hardware-decode/research-conclusion.md`](../olddocs/docs/hardware-decode/research-conclusion.md) | **进入 hardware-decode integration 前先读这一份** |
> | **端到端基准（S9）** | [`../olddocs/docs/hardware-decode/e2e-benchmark.md`](../olddocs/docs/hardware-decode/e2e-benchmark.md) | §0.1 已观测/推断未证/未测三者分离；§8.1 集成行动指南 |
> | **NVEncC 补丁溯源** | [`../olddocs/docs/hardware-decode/nvencc-patch.md`](../olddocs/docs/hardware-decode/nvencc-patch.md) | 集成候选；含 clean-apply 证明与集成前置条件 |
> | **QSVEncC 补丁溯源** | [`../olddocs/docs/hardware-decode/qsvencc-patch.md`](../olddocs/docs/hardware-decode/qsvencc-patch.md) | ⚠️ 仅对 pinned 8.26 生效，非通用声明 |
> | P0-A 硬件解码调研（Phase 1） | [`../olddocs/docs/hardware-decode/`](../olddocs/docs/hardware-decode/) | ⚠️ 个别文档部分过期：`README.md`/`root-cause.md` 中"丢帧在 rigaya reader layer / 确切源码行 Unconfirmed"已被 Phase 2 修正；"永不用 rigaya `--avhw`"建议已被推翻 |
> | 已取代的 AV1 三份评估 + 集成报告 | [`../olddocs/docs/`](../olddocs/docs/) | ❌/⚠️ 见 [`../olddocs/README.md`](../olddocs/README.md) §3.2 |
> | 逐份状态索引 | [`../olddocs/docs/_ARCHIVE-INDEX.md`](../olddocs/docs/_ARCHIVE-INDEX.md) | — |
>
> **读归档文档前先读状态标注**，否则会读到已被推翻的结论。
> 2026-09-12：四条 research 分支已全部并入 `main`，Phase 2 文档随迁入本归档区。

## 📁 [evaluation/](evaluation/) — 评估报告（分类：评估与调研）

| 文件 | 说明 | 状态 |
|---|---|---|
| [`av1_calibration.md`](evaluation/av1_calibration.md) | **★AV1 档位标定报告（2026-08-31 实测定案）**：SVT-AV1 四档 + 硬件 QVBR/ICQ 重标定，VMAF/XPSNR 矩阵与定案依据。数值与档位 JSON 逐键一致 | ✅ **权威（数值）** |
| [`av1_implementation_assessment.md`](evaluation/av1_implementation_assessment.md) | **AV1 三后端（svtav1/nvenc-av1/qsv-av1）实现评估**：Sony/DJI 保留管线（不打 XAVC tag）+ 端到端实测 + 标定状态 | ✅ **权威（路由/管线）** |
| [`hevc_implementation_assessment.md`](evaluation/hevc_implementation_assessment.md) | HEVC 实现生产就绪度评估（重写版）：全量代码重读 + 官方文档/社区实测调研 + 本机复测，判定"有条件生产就绪"与上线条件 | ⚠️ 部分过期（§9 AV1 衔接段已被推翻） |
| [`x265_production_assessment.md`](evaluation/x265_production_assessment.md) | x265 实现生产就绪评估（重写版）：官方文档逐参数核查 + 本机实证 + 生产判定与条件清单 | ⚠️ 部分过期（P0 有 2 项已完成未回填） |
| [`4k-encoder-eval-2026-11-16/README.md`](evaluation/4k-encoder-eval-2026-11-16/README.md) | **4K 编码器全矩阵实测归档（2026-11-16）**：4 硬件编码器 × 4 挡位 × 6 条 30 s 片段（96 输出）+ x265/SVT-AV1 软件对照；含逐片段率-质量、码控撞墙、解码路径、可复现脚本与 SHA-256 校验 | ✅ **权威（实测）** |
| [`4k-encoder-eval-2026-11-18/README.md`](evaluation/4k-encoder-eval-2026-11-18/README.md) | **4K 编码器长测归档（2026-11-18）**：7 条片段（含室内高噪点）、4 硬件编码器 × 4 挡、x265 FAST/HQ、SVT-AV1 FAST/HQ/SMALL；含 QSV 新 ICQ 效果、码控撞墙、对齐矩阵与 SHA-256 校验 | ✅ **权威（长测）** |
| [`4k-encoder-eval-2026-11-19/README.md`](evaluation/4k-encoder-eval-2026-11-19/README.md) | **4K 编码器长测归档（2026-11-19）**：12:00 前不跑 NVENC 的全矩阵复测；硬件 112 输出、软件 42 输出、对齐 18/18；含 11-18 复现性与图表包 | ✅ **权威（长测）** |
| [`qsv-icq-qvbr-20261203/README.md`](evaluation/qsv-icq-qvbr-20261203/README.md) | **QSV HEVC ICQ vs QVBR 对比（2026-12-03）**：17 个 4K 片段、204 次编码；同码率 ICQ 平均高 0.10 VMAF，QVBR 目标码率普遍偏低；含 PDF、图表、原始结果与复现脚本 | ✅ **权威（实测）** |

> **已移入归档的评估文档**（2026-09-12）：`av1_feasibility_report.md`（❌ 已过期）、
> `svt_av1_archival_assessment.md`、`av1_hw_tuning_guide.md`（各 ⚠️ 部分过期）。
> 位置 [`../olddocs/docs/`](../olddocs/docs/)，状态说明见
> [`../olddocs/README.md`](../olddocs/README.md) §3.2。**其原文头部仍保留状态横幅。**

## 📁 [fixtures/](fixtures/) — 测试素材清单（分类：项目自身文档）

| 文件 | 说明 |
|---|---|
| [`a7m5_channel_sync_fixtures.md`](fixtures/a7m5_channel_sync_fixtures.md) | **A7M5 真实素材 channel-sync fixture 清单**：10 类场景（空 CH1/CH2、不同物理位置、已对齐、不同固定 delay、低相关等）；原始大文件不提交仓库，仅路径引用；冻结基线与标定依据见 §15 与 `tests/fixtures/channel_sync/` |

## 📁 [audio-sync-p3/](audio-sync-p3/) — 音频声道同步研究线（分类：调研 / 证据归档）

**P1 常量偏移矫正已上线且未被 P3 改动；P3 是时变延迟 `delay(t)` 的研究线，
且 P3 从未启用任何东西。** 入口是
[`audio-sync-p3/P3-RESEARCH-OVERVIEW.md`](audio-sync-p3/P3-RESEARCH-OVERVIEW.md)。

| 文件 | 说明 | 状态 |
|---|---|---|
| [`P3-RESEARCH-OVERVIEW.md`](audio-sync-p3/P3-RESEARCH-OVERVIEW.md) | **★ 唯一入口**：P3 目的、P1 基线、P3.1–P3.12 每阶段 goal/status/一句话结论/报告位置、当前结论、已验证 vs 未验证、生产状态、P4 下一步 | ✅ 权威（当前状态） |
| [`RESEARCH-SUMMARY.md`](audio-sync-p3/RESEARCH-SUMMARY.md) | 维护者五分钟版：**被证明的 / 被推翻的 / 仍未知的 / 生产安全的 / 明确推迟的** | ✅ 权威（摘要） |
| [`PRODUCTION-HANDOFF.md`](audio-sync-p3/PRODUCTION-HANDOFF.md) | 已安全 / 研究已验证 / **未获生产批准**三类，逐项列出阻塞条件 | ✅ 权威 |
| [`OPEN-DECISIONS.md`](audio-sync-p3/OPEN-DECISIONS.md) | 未决事项登记册（D1–D7）＋"**已决定、不开放**"清单。**不含推荐、不含排序** | ✅ 权威 |
| [`P4-HANDOFF.md`](audio-sync-p3/P4-HANDOFF.md) | P3 已冻结；P4 应先做策略决策而非先写代码；以及 P4 **不应重做**的清单 | ✅ 权威 |
| [`README.md`](audio-sync-p3/README.md) | ⚠️ **冻结的历史文档，不是入口**：原始 P3 阶段的进行中报告，状态行 `P3 NOT JUSTIFIED` 已被后续阶段超越。**原文未改**，只加状态横幅 | ⚠️ 历史 |
| [`PRODUCTION-REQUIREMENTS.md`](audio-sync-p3/PRODUCTION-REQUIREMENTS.md) | P3.9 写成的生产需求（逐条有出处）。**§5/§6 有三句被 P3.10/P3.11 超越**（"从未把 plan 应用到真实音频并重测"等），已在头部横幅逐条标注。**原文未改** | ⚠️ 部分过期 |
| [`FINAL-RESEARCH-SUMMARY.md`](audio-sync-p3/FINAL-RESEARCH-SUMMARY.md) | 逐阶段研究纪要，**只覆盖 P1–P3.8**，不含 P3.9–P3.12 | ⚠️ 覆盖到 P3.8 |
| `audio-sync-p3/p3.10-provenance.md`、`p3.11-provenance.md`、`p3.12-provenance.md`、`provenance.md` | 各阶段 identity + 逐文件 SHA-256 + 复现命令 | ✅ 权威（溯源） |
| [`HANDOFF-CHECKLIST.md`](audio-sync-p3/HANDOFF-CHECKLIST.md) | 12 条要求 + 集成者必须自己复核的事项（§3.3 "`core/` 未被修改"**不是无条件成立的**） | ✅ 权威 |
| [`p3.7-discrepancy-audit.md`](audio-sync-p3/p3.7-discrepancy-audit.md) | **★ P4.5 P3.7 数字冲突取证**：`known_truth.py` 报 `current` 状态序列 `1/22`，文档记 `132/132` —— 根因确认为**口径冲突**：定义 **1a**（期望由**测量掩码**导出，独立 oracle，`current`=**1/22**、全体 **111/132**）vs 定义 **1b**（期望由**策略自述掩码**导出，因引擎定义 `state == derive_states(resolved)` 而**恒真**，**132/132**）。`22` 是单策略行、`132` 是 6 策略 × 22 配对，**不是同一指标**。**修正读法**：`current` 三项检查在 22 例中失败 21 例，把 **195** 个被拒窗口标成 `TRUSTED`（故 `0 fake TRUSTED` 不成立）；**性质不变**（语义过度声称，非算法错误），**幅度**比文档所述更大。两种统计**都保留并标注**；**21 个 FAIL 未删除**；`D2` 仍 `DEFERRED`。含逐案例导出与独立 verifier | ✅ 权威（勘误 + 取证） |
| [`p4.5-baseline-integrity.md`](audio-sync-p4/p4.5-baseline-integrity.md) | **★ P4.5 基线完整性**：冻结 P1 fixture 的身份在 CRLF/LF checkout 下不一致 —— 原始字节哈希被当成**内容**判据。建立 `sha256-lf-normalized-v1` 契约，把 `raw_byte_sha256`（溯源用，永不判定通过/失败）与 `canonical_content_sha256`（验收判据）显式分开。**fixture 一个字节都没改**，历史原始哈希逐字保留；LF checkout 上旧检查 MISMATCH→exit 4 的缺陷被真实复现 | ✅ 权威（完整性契约） |
| [`p4.6-time-varying-production.md`](audio-sync-p4/p4.6-time-varying-production.md) | **★ P4.6 时变同步生产实现**：把 `core/audio_sync_tv.py` 里早已存在、却无人导入的逐窗修正能力接入生产。**显式 opt-in**：`policy` 与 `coordinate` **没有默认值**，缺任一个即 `Refused`（D2/D5 仍未决，实现默认值绝不冒充产品语义）。缺口策略/坐标合同表、逐窗证据与状态契约、原子 PCM 写入、稳定拒绝码、独立逐样本复测 | ✅ 权威（实现记录） |
| [`p4.6-real-corpus.md`](audio-sync-p4/p4.6-real-corpus.md) | **★ P4.6 真实素材六对**（C1305/C1306 × CH3→CH1/CH2/CH4）：**6/6 逐字节复现 P3.11 冻结修正 PCM**；两个**互不相同**的独立判据（施加机制 vs 估计质量）；残差分两个总体报告；**如实记录逐轨时变步骤在真实语料上不可达**（测量证据门先拒，门未被放宽） | ✅ 权威（真实素材） |
| [`p4.8-measurement-geometry.md`](audio-sync-p4/p4.8-measurement-geometry.md) | **★ P4.8 测量几何标定**：固定 `search_window_ms=80`/`coarse_rate=8000`/`min_confidence=0.3`/`min_usable_fraction=0.6` 等全部其余参数，只变 `frame_ms`/`hop_ms`（**200/100 = shipped**、500/250、1000/500、2000/1000）。**三个问题分开回答、不合并成单个 PASS**：A 测量有效性 / B 生产可达性 / C 修正正确性。**不降低任何门、不改生产代码**（`core/` `1kt.py` `production/` diff 为空）。核心结论：**没有任何一个几何在所有素材类别上占优** —— 定延迟合成上四者全同；漂移合成上 **200/100 最好**（plan coverage 1.000 vs 0.189）；真实素材上 **2000/1000 最好**（0.748 vs shipped 的 0.458，shipped 反而 REFUSE）；过渡分辨率代价 200/100 = **0.100 s** vs 2000/1000 = **1.800 s**（18×）。因此**生产默认保持 200/100 不变**，D2/D3/D5 状态不变 | ✅ 权威（标定结论） |
| [`p4.8-provenance.md`](audio-sync-p4/p4.8-provenance.md) | **P4.8 溯源**：本阶段改了什么（**1 个测试文件** + 文档），以及**证明了没改什么**（`git diff 153d4c6 HEAD -- core/ 1kt.py production/` **为空**，即几何参数不是本阶段拨动的生产开关）。含**注册 ≠ 执行**的矩阵对账（705 注册 / 2803 attempted / 2801 PASS / 2 FAIL（均为已被取代的旧控制行）/ 0 BLOCKED / 37 NOT RUN，其中 36 为**素材不可跑**、真实缺口 **0**）、2135 个"执行但未注册"单独报告、冻结 fixture 哈希、以及 **10 个 harness 缺陷（0 个生产缺陷）** | ✅ 权威（溯源） |
| [`p4.9a-short-clip-revalidation.md`](audio-sync-p4/p4.9a-short-clip-revalidation.md) | **★ P4.9A 短素材固定延迟复测**：对 `testsets/20260903` + `testsets/20260904` 两批真实短素材（929 文件 / 91 GB，其中 **137 条**为四路单声道 PCM 短片）复测现有 **fixed-delay** 路径。含素材清单与身份判定（**不从文件名猜通道**）、生产测量与生产门逐项结果、片内稳定性（独立 verifier 的分块滞后）、跨片一致性、真实 correction 与**独立残差**、以及一条**已知延迟的正对照**。不降低任何门、不改生产算法与默认值；D2/D3/D5 状态不变 | ✅ 权威（短素材复测） |
| [`p4.9a-provenance.md`](audio-sync-p4/p4.9a-provenance.md) | **P4.9A 溯源**：语料只读性如何可验证、复用了哪些生产代码（**未新增 parser / estimator / 算法**）、独立 verifier 为何不是估计器的伪装（逐项对比表），以及那个"对静音通道给出答案"的 verifier 缺陷是如何被发现并修掉的 | ✅ 权威（溯源） |
| [`p4.9b-residual-calibration.md`](audio-sync-p4/p4.9b-residual-calibration.md) | **★ P4.9B 受控残差标定**：R1 已知真值端到端残差（恒定延迟下**估计误差 0、校正后残差 0**；分段/过渡处误差来自**每 30 s 窗一个移位**这一坐标语义，最大 700 samples）、R2 每个门项对 accepted population 的敏感度（**提高 coverage ≠ 提高精度**）、R3 误差 vs 带宽/SNR、R4 独立 verifier 分歧。含一个真实 verifier 缺陷（负滞后轴映射错误，**P4.9A 的 verifier 同样存在**）的定位、修复与对既有结论影响范围的核查 | ✅ 权威（标定证据） |
| [`p4.9b-provenance.md`](audio-sync-p4/p4.9b-provenance.md) | **P4.9B 溯源**：复用了哪些生产代码（**未新增 estimator / parser / plan / 算法**）、三类语料如何被**分开统计**（A 短素材 / B 长素材 / C 合成真值）、那个改变了已发布数字的 verifier 缺陷及其**影响范围核查**（负延迟侧两实现完全一致 → P4.9A 的 CH3→CH1/CH2 结论成立；CH3→CH4 残差被更正），以及 D2/D3/D5 决策记录 | ✅ 权威（溯源） |
| [`p4.10-real-source-qualification.md`](audio-sync-p4/p4.10-real-source-qualification.md) | **★ P4.10 真实素材资格与真值获取**：对全机 193 个媒体容器完成探测（**0 probe 错误**），按 G0/G1/G2/G3 分级 —— **G0 27 / G1 166 / G2 0 / G3 0**，唯一被文件名暗示的"延时"候选**经核实无音轨**故被拒。并**实测证明**生产语料唯一能过门的通道对（CH3→CH4）是**同一路馈送的两个内部重合输入**（137 条片段实测互相关中位 0.831、滞后中位 **0.06 sample**、范围 4.55）→ P4.9A 的"零偏移"是**接线性质**，**不是无线链路延迟的测量**。另含真实立体声素材上的双方法一致性核查（4/4 一致）。结论 `REAL_GROUND_TRUTH = BLOCKED`，并给出可直接执行的**最小真实采集方案** | ✅ 权威（资格与采集） |
| [`p4.10-provenance.md`](audio-sync-p4/p4.10-provenance.md) | **P4.10 溯源**：哪些是**读取而非重跑**（未重解码长素材、未重跑 P4.8/P4.9A/P4.9B 矩阵）、跨阶段 verifier 依赖为何**显式携带**而不是跨目录 import、以及 D2/D3/D5 记录 | ✅ 权威（溯源） |
| [`p4.10-acquisition-protocol.md`](audio-sync-p4/p4.10-acquisition-protocol.md) | **★ P4.10 采集方案（可直接执行）**：用现有 Sony A7M5 把**参考直连**与**无线接收输出**录进**同一个文件的同一条时钟**（4 路 mono PCM / 48 kHz / 24-bit），从而把跨设备时基问题彻底消除；含接线图、测试信号（200 Hz–8 kHz 带限噪声，**因为 P4.9B 实测带宽不匹配会产生零可测帧**）、两端 marker（并用 5000 次噪声零假设实测证明可检测性）、时长与重复次数的**理由**、真值如何由**构造**成立、以及**电缆对电缆校准 take**（这一步是"两条路径都录了"变成"两者偏移有意义"的关键）。含操作者必须交付的 manifest 字段与验收/失败条件 | ✅ 权威（采集方案） |
| [`p4.11-acquisition-tooling.md`](audio-sync-p4/p4.11-acquisition-tooling.md) | **★ P4.11 采集工具链与端到端预检**：审计发现 P4.10 报告里"录完即自动分析"的说法**当时并不成立** —— 唯一相关代码都在被 gitignore 的 `work/` 下，**干净 clone 跑不了任何一步**。本阶段把它变成**受版本控制、可重复验证**的工具：解析协议中四处歧义（**marker 时长 20 ms vs 0.5 s 经实测定为 20 ms 并就地更正**、精确时间轴、延迟符号与校准公式、marker 不一致的处置），并实现确定性信号生成、operator 包、preflight（执行状态与数据状态分离、封闭 reason code）、以及**真实调用生产 API** 的 ingest。端到端 **33 值检查 / 9 control / 0 FAIL**；未改任何生产代码或阈值。`ACQUISITION_READY = YES`，`REAL_GROUND_TRUTH` 仍 `BLOCKED`（只差 16 次实际录音） | ✅ 权威（工具链） |
| [`p4.11-provenance.md`](audio-sync-p4/p4.11-provenance.md) | **P4.11 溯源**：受版本控制的工具为何放在 `tests/audio_sync_acquisition/` 而**不是 `tools/`**（`.gitignore:32` 整体忽略 `tools/`，其中只有 ffmpeg/ffprobe/GPAC 等二进制，`git ls-files tools` 为空）、复用了哪些生产 API（**未重写 estimator / gate / plan / apply**）、以及构建过程中发现并修掉的 **8 个 harness 缺陷**（每一个都先产生了看似可信的错误答案） | ✅ 权威（溯源） |
| 其余 `measurement/validity/trajectory/long-duration/correction/…` | 各专题设计文档，属 P3.1–P3.8 时期 | ⚠️ 见各自内容 |

> **引用审计结论（2026-10 cleanup）**：本目录历史文档**一律未改写**。已发现并
> 以**头部横幅**方式（不改原文）标注的索引问题见
> [`P3-RESEARCH-OVERVIEW.md`](audio-sync-p3/P3-RESEARCH-OVERVIEW.md)
> 的"Historical documents that no longer state current status"一节，
> 其中包括两处**至今未被任何文档调和**的矛盾（P3.2 的 `NOT VALIDATED` 与
> P3.10/P3.11 实测到的大幅中位数改善）。**该矛盾被记录为未决项，未被"修好"。**

## 📁 [audio-sync-p4/](audio-sync-p4/) — 音频同步**生产化**（分类：生产工程 / 策略待批）

**P3 是研究线（已冻结）；P4 是生产化线。P4 实现了一个逐窗时变修正的生产模块，
它默认 OFF，且没有被任何生产模块 import。**

> **P4.1–P4.4 之后的当前状态**（这一段是索引里的现状说明，不是历史结论）：
>
> ```text
> P4.4 起：验证过的 FIXED-DELAY 子集已进入生产（--channel-sync / --audio-plan，均为 opt-in）
>          由唯一入口 core.audio_models.correction_eligibility() 判定
>          逐窗时变路径仍然 OFF（无生产模块 import，有测试断言）
>          默认路径未变（实测：0 次 PCM 调用）
>          drift correction / resampling 未启用；算法改动 = 0
>          D2 = DEFERRED、D3 = NOT ESTABLISHED、D5 = DEFERRED
> ```
>
> 读 **`production-contract.md`** 拿当前契约；读 **`known-limitations.md`**
> 拿未绿清单。上面那句"它默认 OFF"对**逐窗时变模块**仍然成立。

| 文档 | 内容 | 状态 |
|---|---|---|
| [`README.md`](audio-sync-p4/README.md) | **★ 入口**：当前状态块（P4.1–P4.4、启用范围、生产历史）+ P4 原文（保留未改）、状态表、怎么跑验证 | ✅ 权威（当前状态） |
| [`production-contract.md`](audio-sync-p4/production-contract.md) | **★ 生产契约（唯一规范入口）**：启用范围、九个状态的真实语义、`correction_eligibility()`、`offset_samples` vs `raw_offset_samples`、证据传播与**安全终止点**、fail-closed、默认路径、仍未决项 | ✅ 权威（契约） |
| [`known-limitations.md`](audio-sync-p4/known-limitations.md) | **未绿清单（单一入口）**：21 个 FAIL / BLOCKED / XFAIL / NOT ESTABLISHED / KNOWN LIMITATION，以及仓库中不存在的证据 | ✅ 权威（限制） |
| [`evidence-freeze.md`](audio-sync-p4/evidence-freeze.md) | P3 证据冻结：哪些数字可以引用、出自哪个 artifact；含 **10 处 P3 摘要与自身明细表不符**的登记 | ✅ 权威 |
| [`policy-matrix.md`](audio-sync-p4/policy-matrix.md) | 缺口策略 / 坐标合同 / 启用与否 **三张完整证据矩阵**（真实 P3 数据，不排序、不推荐） | ✅ 权威 |
| [`coordinate-decision.md`](audio-sync-p4/coordinate-decision.md) | 三个问题分开回答（测量位置 / 施加位置 / 输出样本坐标），真实样本坐标下的首个分歧点 | ✅ 权威 |
| [`gap-policy-decision.md`](audio-sync-p4/gap-policy-decision.md) | `TRUSTED` / `UNRESOLVED_GAP` / `REENTRY` 的精确语义；hold / 不修正 / 插值 的差别 | ✅ 权威 |
| [`residual-acceptance.md`](audio-sync-p4/residual-acceptance.md) | 误差预算（含出处）；**结构门 A1–A8 + N1–N6**；阈值为何**未建立**、需要什么实验才能建立 | ✅ 权威 |
| [`implementation.md`](audio-sync-p4/implementation.md) | 生产 API 与实现；为什么默认 OFF 是**结构性保证**而非开关 | ✅ 权威 |
| [`validation.md`](audio-sync-p4/validation.md) | 全部验证记录：**30/30 逐字节复现 P3.11 修正后 PCM**、180 例回归、内存/性能/长跑；**末尾追加 P4.1–P4.4 汇总**（每个套件的当前状态、命令、以及"资源阻塞 ≠ 代码失败"的区分） | ✅ 权威 |
| [`production-readiness.md`](audio-sync-p4/production-readiness.md) | **逐项状态矩阵**（只有状态词，无分数） | ✅ 权威 |
| [`policy-recommendation.md`](audio-sync-p4/policy-recommendation.md) | **工程建议 vs 产品决定**严格分离；D1/D2/D3/D5/D6/D8 全部标 `REQUIRED` | ✅ 权威 |
| [`provenance.md`](audio-sync-p4/provenance.md) | 分支 / 提交 / 实现哈希 / 语料哈希 / 复现锚点 / 未改动文件复核 | ✅ 权威（溯源） |
| [`static-audit.md`](audio-sync-p4/static-audit.md) | 静态审计：禁用模式、静默异常、依赖方向、内存边界 | ✅ 权威 |
| [`p4.1-provenance.md`](audio-sync-p4/p4.1-provenance.md) | P4.1 审计溯源：被审计源文件哈希、fixture、复现命令 | ✅ 权威（溯源） |
| [`P4-FINAL-REPORT.md`](audio-sync-p4/P4-FINAL-REPORT.md) | 22 节最终报告 | ✅ 权威 |
| [`downstream-audit.md`](audio-sync-p4/downstream-audit.md) | **P4.1 / D6 下游消费者审计**：`UNRESOLVED_GAP` 能否活着抵达消费者。**结论 `BLOCKED`** —— 逐窗状态在生产模型里**没有表示**，而且同一种失效在 shipped 代码里**已经存在**（track 粒度） | ✅ 权威（审计） |
| [`d1-uncertainty-contract.md`](audio-sync-p4/d1-uncertainty-contract.md) | **D1 不确定性生产契约（规范；§9 记录 P4.3 的实现）**：状态词汇、序列化、日志、消费者可见性；最小补丁设计（**feature-gated by construction**）。**策略中立**。§1–§8 保留原文未改 | ✅ 权威（契约） |
| [`p4.2-evidence-integrity.md`](audio-sync-p4/p4.2-evidence-integrity.md) | **P4.2 证据完整性修复**（**本仓库首个有意改变生产行为的阶段**）：复现 → 根因 → 修正采纳门 → 证据字段 → P1 137 语料审计 → 真实语料审计 → D6 复验 → 缺陷家族静态审计 → 全量回归。**状态 `COMPLETE`** | ✅ 权威（修复记录） |
| [`p4.2-provenance.md`](audio-sync-p4/p4.2-provenance.md) | P4.2 溯源：改动了什么（2 个生产文件，前后哈希）与**证明没动什么**（9 个用户文件、冻结 fixture、同步算法） | ✅ 权威（溯源） |
| [`p4.3-production-semantics.md`](audio-sync-p4/p4.3-production-semantics.md) | **P4.3 生产语义收口**：D1 证据契约**已实现**（证据随值抵达消费者）；D2 缺口策略 / D5 坐标合同 `DEFERRED` 且**实现默认值与语义契约分为两个字段**；D8 启用状态正式定义。含**决策编号三向冲突**的调和表、P2 路径同类缺陷的修复（前后**同 harness 实测**）、P1 548 行重放（0 结论变化）。**算法改动 = 0** | ✅ 权威（契约与决定） |
| [`p4.3-provenance.md`](audio-sync-p4/p4.3-provenance.md) | P4.3 溯源：base/head、改动文件与前后哈希、fixture 哈希、测试计数、D1 修订、D2/D5/D8 状态 | ✅ 权威（溯源） |
| [`p4.4-production-enablement.md`](audio-sync-p4/p4.4-production-enablement.md) | **P4.4 生产启用**：验证过的 **fixed-delay** 子集进入生产（P1 `--channel-sync` / P2 `--audio-plan`），由**唯一**的 `correction_eligibility()` 判定；"不合格却带可用数值"**不可表示**。逐状态的支持/不支持表、fail-closed 行为、默认路径实测（**0 次 PCM 调用**）、真实素材验证（正/负/零偏移 + 多声道）。**D2/D3/D5 保持 `DEFERRED`/`NOT ESTABLISHED`**；drift 与 resample 未启用 | ✅ 权威（启用契约） |
| [`p4.4-provenance.md`](audio-sync-p4/p4.4-provenance.md) | P4.4 溯源：改动文件与哈希、**证明未改**算法文件（`sync_estimate` / `sync_fix` / `audio_sync_tv`）、fixture 校验、9 个用户文件状态 | ✅ 权威（溯源） |
| [`production-contract.md`](audio-sync-p4/production-contract.md) | **★ 生产契约（唯一规范入口）**：三条路径的启用状态；九个 `SyncStatus` 与其真实语义；`correction_eligibility()` 的职责与必要条件；`offset_samples` / `raw_offset_samples` 的区别；证据如何传播、**在哪里安全终止**（`ChannelTimeline`）；不合格时的 fail-closed 行为；默认路径保护；**D2/D3/D5 仍未决**。状态名与 reason code 全部从代码读出 | ✅ 权威（契约） |
| [`known-limitations.md`](audio-sync-p4/known-limitations.md) | **未绿清单（单一入口）**：P3.7 `known_truth.py` 的 **21 个 FAIL（既有；P4.5 已查明为口径冲突，FAIL 保留不删）**；`test_coordinates.py` 的 **BLOCKED（机器内存）**及"资源阻塞 ≠ 代码失败"的证据；**T5.4b XFAIL**；D2/D3/D5；已启用路径的已知代价；仓库中不存在的证据及其替代。§7 行尾缺陷已标 `RESOLVED` | ✅ 权威（限制） |
| [`documentation-provenance.md`](audio-sync-p4/documentation-provenance.md) | **本次文档整合的来源记录**：新建/修改了哪些文档、历史语义是否保留、从 `work/` 晋升了什么、什么被有意排除及原因、`.gitignore` 审查结论、**建议但未创建的文件及理由**、canonical 映射 | ✅ 权威（文档溯源） |
| [`p4.5-baseline-integrity.md`](audio-sync-p4/p4.5-baseline-integrity.md) | **P4.5 Part A — 冻结 P1 基线跨平台完整性（`FIXED`）**：验收哈希原先取**检出字节**的 SHA-256，因此依赖行尾（Windows CRLF `36242616062FFEC2…` vs GitHub LF `7B1FB2DCAEECBA4B…`），在干净 LF checkout 上审计 `ABORT exit 4`。新增版本化契约 **`sha256-lf-normalized-v1`**（`raw_byte_sha256` 仅供溯源 / `canonical_content_sha256` 才是验收），两种行尾归一到 **`7B1FB2DCAEECBA4B…`**；真实内容改动**仍然**失败。**fixture 未改**（内容 0 / 行数 0 / 字段 0）；历史 raw 哈希**原样保留**；fail-closed 保留 | ✅ 权威（修复记录） |

> **一句话状态**：固定偏移 `VALIDATED`；时变测量 `VALIDATED`；真实 PCM 施加
> `VALIDATED`；六通道对 E2E `VALIDATED`；**缺口策略 `DEFERRED`、坐标合同
> `DEFERRED`、残差阈值 `NOT ESTABLISHED`、生产特性 `OFF`**。
> 总体：**READY FOR PRODUCTION POLICY** —— 即"实现完成、等待产品策略批准"。
>
> **P4.1（D6 下游审计）补一句**：`UNRESOLVED_GAP` **无法**活着抵达生产消费者，
> 而且同一种"有数字就等于已测量"的失效**已经在 shipped 代码里存在**（track 粒度：
> `channel_sync` 算出覆盖率、用它把门、然后采纳一个**不再复核覆盖率**的回退分支，
> 写出 `decision="fixed", reason=None`）。因此 **D6 = `BLOCKED`**。
>
> **P4.2 已修复该缺陷（状态 `COMPLETE`）**：采纳门现在作用于**被采纳的那个估计**，
> 并在写入 `fixed` 前再做一次最终证据门；证据（可用帧 / 总帧 / 覆盖率 / 置信度）
> 附加到每一行。效果经三条独立证据确认：源码审计（51 模块，0 未复核）、
> 35 例证据完整性回归、以及真实语料（六对里五对从 `SUCCESS` 改为
> `LOW_CONFIDENCE`，而覆盖率确实达标的那一对 74.4 % 仍然成功）。
> **P1 算法未改**（`sync_estimate.py` / `sync_fix.py` 哈希与 P3 一致），
> 改的是**分类**，不是修正。
>
> **P4.3（生产语义收口，状态进行中）再补一句**：P4.2 之后剩下的问题不再是
> "有没有证据门绕过"，而是"证据语义正确之后，生产契约是什么"。
>
> * **D1 证据契约 = 已决定并实现**：`AudioSyncResult` 现在携带
>   `usable_frames` / `total_frames` / `coverage`，并向上贯通到
>   `AudioTrack` / `AudioChannelRef` / `AlignmentOutcome`；`None` 表示
>   "未陈述"而**不是** 0，因此**历史记录与外部输入不因新增字段而改变结论**
>   （冻结的 P1 137 语料 **548 行重放、0 处结论变化**）。
> * **同类缺陷的第二处实例被找到并修复**：`core/audio_sync.py`（P2 对齐路径）
>   的质量门**从来没有覆盖率这一项**（文档却声称与文件级管线同一套），于是
>   coverage 20.5 % 的估计会被发布为 `success` 并写进 offsets。修复前后由
>   **同一个 harness 分别对 `97e1504` 抽取树与当前树实测**：改前
>   `success/offset=480/applied=1`，改后 `failed/无 offset/applied=0`，
>   而对照组（覆盖率 94.9 %）在两次运行中都成功。
> * **D2 缺口策略 / D5 坐标合同 = `DEFERRED`**，并且**实现默认值**与**语义契约**
>   在代码里是两个字段（`core/audio_sync_tv.DECISION_STATUS`），有测试保证二者
>   不会被混为一谈。D2 不被决定的理由是 P4 的实测结论：**没有一列占优**，
>   区分各候选的那些行取决于缺口内不连续点的位置 —— 而那**不可观测**。
> * **D8 启用状态 = 正式定义**：默认路径不变；`core/audio_sync_tv.py` 仍然
>   **不被任何生产模块 import**（结构性 OFF，不是开关）；启用 `D8-C` 未取。
> * **算法改动 = 0**：`sync_estimate.py` / `sync_fix.py` / GCC-PHAT / P1 修正
>   数学 / 六对 E2E 修正机制全部未动。
>
> **P4.4（生产启用）最后一补**：把"能不能修"这个问题从**每个 consumer 各自
> 判断**收敛成**唯一入口** `core.audio_models.correction_eligibility()`。
>
> * **验证过的 fixed-delay 子集进入生产**：P1（`--channel-sync`）与 P2
>   （`--audio-plan` + 显式 `sync.reference`）两条 opt-in 路径都由该入口管辖。
>   在此之前三条消费路径各自只看 `status`，**没有一条看证据**。
> * **不变量是结构性的**：不合格的判定**不携带 offset**（`offset_samples =
>   None`），"测出来了但不采用"的值仍可读 `raw_offset_samples` 供报告陈述。
>   `FixedDelayPlan.offsets()` 只含合格条目。U1 的
>   "数字存在 == 测量存在" 因此在类型层面不可表示。
> * **默认路径实测未变**：把所有 PCM 入口打桩后跑无 opt-in 的生产调用，
>   `run_channel_sync` / `estimate_sync` / `apply_sync_result` /
>   `resolve_timeline` / `AudioPCMReader` 全部 **0 次调用**，0.035 ms，未触碰
>   任何文件。
> * **真实素材验证**：注入 +1200 / −600 / 0 样本的四声道 A7M5 素材，实际施加
>   的移位与注入值逐条相符（符号与大小），修正后由 harness **自写的**互相关
>   独立复测残差为 **0 样本**。
> * **time-varying / 逐窗路径仍未启用**：`CorrectionPlan` 的构造函数要求
>   `policy=` 与 `coordinate=`，接进生产等于顺手决定 D2 与 D5 —— 因此本阶段
>   用**固定延迟计划**（无 policy、无 coordinate）满足链路中的计划一步。
> * **D2 = `DEFERRED`、D3 = `NOT ESTABLISHED`、D5 = `DEFERRED` 全部保持不变**；
>   drift correction 与 resampling 未启用。
>
> **P4 没有替产品做决定，也没有改动任何默认行为。** 模块 `core/audio_sync_tv.py`
> 与套件 `tests/audio_sync_p4/` 都是 tracked 代码，且**不 import `work/`**，
> 因此它不受 P3 D7（实现存放在 gitignored `work/`）的影响。

## 📁 [reference/](reference/) — 参考资料（分类：第三方一手资料存档）

厂商官方文档、上游源码片段、GPU 能力探测报告、社区实测抓取等**外部一手资料**，
按厂商分目。目的是让项目文档里的引用可追溯。

| 目录 | 文件数 | 内容 |
|---|---|---|
| `reference/svt-av1/` | 109 | SVT-AV1 官方文档 + PSY fork + 社区归档实践 + 速度/质量基准 |
| `reference/x265/` | 78 | x265 官方 CLI/preset/releasenotes + 社区调研抓取 |
| `reference/qsv/` | 18 | QSVEncC 官方选项 + 逐 GPU 能力探测 + 关键 issue 全文 |
| `reference/nvenc/` | 12 | NVEncC 官方选项 + 各代 GPU 能力探测 + NVIDIA/媒体实测 |
| `reference/vce/` | 7 | VCEEncC 官方选项/Readme + AMF 编码 API + RDNA3 探测 |
| `reference/misc/` | 2 | 零散网络调研存档 |

> ★ **逐份清单、命名与权威性约定（同一文档有多份副本时该信哪一份）见
> [`reference/README.md`](reference/README.md)。**
>
> 本索引不再重复 reference/ 的细节——此前两处各维护一份清单，已合并到一处，
> 避免再次出现"两处不一致"。
>
> 2026-09 梳理时清理了 4 个**内容完全相同的精确重复文件**（`official/Parameters.md`、
> `official/Appendix-Film-Grain-Synthesis.md`、`src/CHANGELOG.md`、
> `src/CommonQuestions.md`），权威副本保留在 `svt-av1/` 根下。
> 带 `# Source: <URL>` 首行的抓取件**未动**——那是出处证据，不是冗余。





