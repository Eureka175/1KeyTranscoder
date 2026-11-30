# 2026-11-21 完整测试报告（13:46–20:00 窗口）

> 目标：完整测试 + 硬件优先 + 短测试先行 + 成品分析  
> 配置：NVENC +2、x265 +2；QSV 沿用 11-18 ICQ；包版本 v0.9.16  
> 系统：高性能电源计划；AC/DC 不休眠；合盖不动作；keep-awake 持续运行

## 1. 短测试（先行）

| 测试 | 结果 |
|---|---|
| 单元测试 | **1133 PASS / 2 环境性 FAIL**（真实 Sony 语料缺失） |
| 全格式对齐（6 编码器 × 3 源） | **18/18 PASS** |
| HDR 硬件回归（NVENC/QSV HEVC+AV1） | **8/8 PASS**，`arib-std-b67/bt2020` 全保留 |
| v0.9.16 包硬件冒烟 | **5/5 PASS**（8-bit→10-bit、422 保真、QSV 422 降级、手动 depth8） |

## 2. 完整硬件矩阵（复跑）

- 7 条 30 s 片段 × NVENC HEVC/AV1 + QSV HEVC/AV1 × UHQ/HQ/SMALL/FAST
- **16 cells / 112 输出，全部 rc=0**
- 实际耗时：**3 小时 17 分**（14:08–17:25）
- 输出格式实测：**108 × `yuv420p10le` + 4 × `yuv422p10le`**（NVENC HEVC 处理 Sony 4:2:2 的 4 个挡位），无 8-bit 输出
- Profile：Main 10 / Main / Rext 均符合预期

## 3. 复现性：本次 vs 上午全硬件矩阵

| 编码器/挡位 | 码率差 | VMAF 差 | 耗时差 |
|---|---:|---:|---:|
| NVENC HEVC 四挡 | ≤±0.01 Mbps | ≤±0.002 | -1.6 ～ -0.1 min |
| NVENC AV1 四挡 | 0.00 Mbps | 0.0000 | -0.5 ～ -0.2 min |
| QSV HEVC 四挡 | 0.00 Mbps | 0.0000 | -0.9 ～ -0.6 min |
| QSV AV1 四挡 | 0.00 Mbps | 0.0000 | -0.8 ～ -0.4 min |

**结论：位深/色度/码率/VMAF 完全可复现；高性能电源使耗时略降。**

## 4. +2 vs 11-19 原值（本次全硬件矩阵）

| 编码器/挡位 | 码率变化 | VMAF 变化 |
|---|---:|---:|
| NVENC HEVC UHQ / HQ / SMALL / FAST | -12.6 / -12.9 / -11.2 / -13.2% | -0.030 / -0.034 / -0.009 / -0.014 |
| NVENC AV1 UHQ / HQ / SMALL / FAST | -13.4 / -21.8 / -22.8 / -22.7% | -0.021 / -0.089 / -0.133 / -0.101 |
| QSV HEVC 四挡 | 约 -0.4% | +0.002 |
| QSV AV1 四挡 | 0.0% | 0.000 |

### 撞墙

- ✅ Action4 昼 NVENC FAST/HQ/SMALL：mean/cap 91/88/90% → 68/66/67%；
- ✅ 室内噪点 NVENC AV1 HQ：92% → 72%；
- ❌ 室内噪点 **NVENC HEVC UHQ 仍 99%**、**NVENC AV1 UHQ 仍 100%**；
- ❌ 舞团夜 AV1 UHQ p95 仍约 116%。

## 5. 软件矩阵（上午已完成）

| 编码器/挡位 | 码率变化 vs 11-19 | VMAF 变化 |
|---|---:|---:|
| x265 HQ | 34.1→22.8 Mbps（-33.0%） | -0.253 |
| x265 SMALL | 13.9→9.4 Mbps（-31.8%） | -0.398 |
| x265 FAST | 17.9→12.0 Mbps（-32.7%） | -0.339 |
| SVT-AV1 四挡 | 与 11-19 完全一致 | 0 |

x265 全 21 输出、SVT 全 21 输出，均 rc=0。

## 6. 批量成品审计（优先分析项）

`I:\2026.09.24` → `F:\Pictures\2026\202609\20260922举人`

- 源 84 / 输出 83；唯一缺失为 `DJI_20260922204610_0314_D.MP4`，该源仅 0.02 GB 且 `ffprobe` 无流，属于**源损坏**；
- 83/83 输出 **10-bit**，分辨率/时长/帧率/音频轨数/色度/HDR/末尾 2 s 解码全部正常；
- 83/83 无 `rtmd`/`dbgi`/`djmd`，但批次日志明确使用 `--no-metadata`，属于**配置预期**；若必须保留元数据需去掉该参数重跑。

详见 `work/batch_analysis_20260922/REPORT.md`。

## 7. 结论与剩余

**通过**：硬件全路径、格式策略、HDR、包、软件 +2 矩阵、批量成品格式完整性。

**未解决**：
1. 室内噪点 NVENC HEVC/AV1 UHQ 仍撞 cap；
2. x265 UHQ / SVT UHQ 4K 未跑（速度不可行）；
3. 两个长片 C0070 / C0524 未跑；
4. 真实 Sony/DJI 保留 E2E：`testsets/` 缺失，BLOCKED；
5. QSV 4:2:2 capable GPU：本机 caps `422=False`，BLOCKED。

## 8. 文件

- 硬件本次：`work/hw4k_matrix_20261121_run2/`（`metrics.csv`、`state.jsonl`）
- 硬件上次：`work/hw4k_matrix_20261121_hw/`
- 软件：`work/sw4k_matrix_20261121_final/`、`work/svt4k_matrix_20261121_final/`
- 对齐：`work/alignment_matrix_20261121_run2/matrix.json`
- 包冒烟：`work/pkg_smoke_hw_20261121_run2/`
- 批量审计：`work/batch_analysis_20260922/`
- 最新包：`K:\1KeyTranscoder-v0.9.16-win64-selfcontained.zip`

## 9. 补录：长片 C0524 硬件 E2E（19:42–19:48 完成）

源：`I:\2026.09.24\FX3\C0524.MP4`（C0070 在当前源目录中不存在）

| 项 | 源 | 输出 |
|---|---|---|
| 视频 | H.264 High 4:2:2 / 3840×2160 / 50 fps / 10-bit | **HEVC Rext 4:2:2 / 3840×2160 / 50 fps / 10-bit** |
| 时长 | 2679.36 s | **2679.36 s（完全一致）** |
| 音频 | PCM 2ch | **PCM 2ch** |
| 大小/码率 | 71.54 GB / 213.6 Mbps | **16.01 GB / 47.8 Mbps（-77.6%）** |
| 元数据 | Sony `rtmd` data track | **`rtmd` data track 保留** |

- 编码：NVENC HEVC HQ，约 **29.2 fps**，视频编码 76.5 min；
- 全检查 `check=full`：**PASS**；
- 元数据：**PRESERVED=44 MODIFIED=0 MISSING=0**；
- Gyroflow：**PASS**（5,358,720 IMU samples，identifier/timeline match）；
- 详细 selfcheck：**52 PASS / 0 FAIL / 0 SKIP**；
- 总耗时约 2 h 07 min（含 metadata/自检）。

**长片 P0 缺口：C0524 已通过；C0070 源文件不在当前 `I:\2026.09.24`，仍待补。**
