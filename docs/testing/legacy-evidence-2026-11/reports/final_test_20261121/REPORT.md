# 2026-11-21 测试汇总报告

> 时间：08:00–13:00 窗口；硬件路径 + 软件矩阵 + 批量成品审计  
> 配置：NVENC +2、x265 +2；QSV 沿用 11-18 ICQ；包版本 v0.9.16

## 1. 批量成品审计（优先项）

源：`I:\2026.09.24`  
输出：`F:\Pictures\2026\202609\20260922举人`

| 项 | 结果 |
|---|---|
| 源视频 / 输出视频 | **84 / 83** |
| 源总大小 / 输出总大小 | 约 **697.7 GB / 67.7 GB** |
| 输出位深 | **83/83 = 10-bit** |
| 缺失 | **1**：`Mavic4P/DJI_20260922204610_0314_D.MP4` |
| 额外文件 | 0 |
| 时长/分辨率/帧率/音频轨数/色度/HDR/末尾解码 | **83/83 全部通过** |
| 元数据 | **83/83 缺失 `rtmd` / `dbgi,djmd`** |

### 判定

1. **格式与完整性正常**：83 个成品全部可解码、10-bit，分辨率/时长/帧率/音频/色度与源一致；末尾 2 s 解码检查全部通过。
2. **唯一缺失是源文件损坏**：该源只有 0.02 GB，`ffprobe` 无任何流；不是编码失败。
3. **元数据缺失是配置预期**：批次日志明确显示 `--no-metadata`  
   （`META_POLICY ... no_metadata: sony/dji preservation skipped, ordinary transcode path used`）。  
   如果这批成品要求保留 Sony/DJI 元数据，则**不能使用当前批次**，需要去掉 `--no-metadata` 重跑；如果只要求普通视频成品，则状态正常。

逐文件：`work/batch_analysis_20260922/REPORT.md` / `metrics.csv` / `metrics.json`

## 2. 硬件路径

| 项 | 结果 |
|---|---|
| 全硬件 4K 矩阵 | **16 cells / 112 输出，全 rc=0** |
| 硬件对齐（NVENC/QSV ×3 源） | **6/6 PASS** |
| HDR 硬件回归 | **8/8 PASS**，HDR 标签全部保留 |
| v0.9.16 包硬件冒烟 | NVENC/QSV 8-bit→10-bit；NVENC 422 保真；QSV 422→420/10；手动 depth8→8-bit |
| 全格式对齐（6 编码器 ×3 源） | **18/18 PASS** |

### +2 与 11-19 原值对比（硬件全片段平均）

| 编码器/挡位 | 码率变化 | VMAF 变化 |
|---|---:|---:|
| NVENC HEVC UHQ / HQ / SMALL / FAST | -12.6% / -12.9% / -11.2% / -13.2% | -0.030 / -0.033 / -0.010 / -0.014 |
| NVENC AV1 UHQ / HQ / SMALL / FAST | -13.4% / -21.8% / -22.8% / -22.7% | -0.021 / -0.089 / -0.133 / -0.101 |
| QSV HEVC / AV1 | 基本不变 | 基本不变 |

### 撞墙

- ✅ Action4 昼 NVENC FAST/HQ/SMALL：mean/cap 91/88/90% → 68/66/67%，撞墙解决；
- ✅ 室内噪点 AV1 HQ：92%→72%；
- ❌ 室内噪点 **NVENC HEVC UHQ 仍 99%**、**NVENC AV1 UHQ 仍 100%**；
- 舞团夜 UHQ 缓解到 87–94%，AV1 UHQ p95 仍 116%。

完整报告：`work/hardware_test_20261121/REPORT.md`

## 3. 软件矩阵（+2）

| 编码器/挡位 | 码率变化（vs 11-19） | VMAF 变化 | pipeline fps |
|---|---:|---:|---:|
| x265 HQ | 34.1→22.8 Mbps（-33.0%） | -0.253 | 2.43 |
| x265 SMALL | 13.9→9.4 Mbps（-31.8%） | -0.398 | 3.11 |
| x265 FAST | 17.9→12.0 Mbps（-32.7%） | -0.339 | 9.01 |
| SVT-AV1 FAST/HQ/SMALL | 与 11-19 完全一致 | 0 | 8.5–16.1 |

- x265 +2 全 7 片段 21 输出，全 rc=0；
- SVT-AV1 未改参数，结果与 11-19 逐项一致，作为交叉校验；
- 全格式对齐矩阵 18/18 PASS（含 x265/SVT）。

## 4. 包

- 最新包：`K:\1KeyTranscoder-v0.9.16-win64-selfcontained.zip`
- 包内版本：0.9.16
- 包内配置：NVENC +2、x265 +2
- 完整性：62/63 PASS（唯一 FAIL 为 dirty dev build 标记）

## 5. 剩余/未解决

| 项 | 状态 |
|---|---|
| 室内噪点 NVENC HEVC/AV1 UHQ 仍撞墙 | 未解决，需 +3/+4 或调 cap |
| x265 UHQ / SVT UHQ 4K | 未跑（速度不可行） |
| 两个长片 C0070 / C0524 | 未跑 |
| 真实 Sony/DJI 保留 E2E | `testsets/` 缺失，BLOCKED |
| QSV 4:2:2 capable GPU | 本机 caps 422=False，BLOCKED |

## 6. 文件

- 批量审计：`work/batch_analysis_20260922/`
- 硬件：`work/hw4k_matrix_20261121_hw/`
- 软件 x265：`work/sw4k_matrix_20261121_final/`
- 软件 SVT：`work/svt4k_matrix_20261121_final/`
- 全对齐：`work/alignment_matrix_20261121_full/matrix.json`
- 包冒烟：`work/pkg_smoke_hw_20261121/`
- 暂停的 x265 旧记录：`work/longtest_20261120_final/PAUSED.md`
