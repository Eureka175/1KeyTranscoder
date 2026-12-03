# x265 offline matrix 2026-11-23 — completed analysis

> Run completed **2026-11-29 23:01**；本文件分析完成于 **2026-12-02**。
> 原始矩阵：`F:\x265-offline-matrix-20261123`；结果目录：
> `F:\x265-offline-matrix-20261123\matrix_runs\run_unattended`。
> 本仓库证据快照：[evidence/x265_offline_matrix_20261123/](evidence/x265_offline_matrix_20261123/)。

## 1. 运行状态

| 项目 | 值 |
|---|---|
| 产品基线 | 1KeyTranscoder **0.9.21**（`x265.json` 与当前 v0.9.24 相同） |
| 输出 | **1356** 个 metrics |
| 质量尺度 | **1280 宽 VMAF**（不是 native） |
| 段长 | S-Log3 为 10 s trim；standard 为原始短段 |
| 错误 | 4 个，全部为 `presets_slog3/20261109_C1635_trim.MP4` 的产品基线 |
| 结果包 | `matrix_runs/run_unattended/exports/matrix_results_20261129_230109.zip`（66 MB） |

`20261109_C1635_trim.MP4` 在 v0.9.21 产品基线四个档位都触发
`wrapped_avframe` 编码错误；用当前 **v0.9.24.1** 源码复测 `FAST` 已成功
（rc=0、输出 14.7 MB），因此这不是当前版本的阻断项，而是旧基线的
数据流/解码兼容问题。

## 2. 重要修正：matrix 的 product bpp 原先包含音频

`analyze.py` 的旧 `probe()` 把所有 packet 的 size 都算进 `video_bytes`，
但 product 输出保留音频/数据轨，所以 `presets_*` 的 bpp / video_kbps
被音频轨显著高估。direct CRF / params / budget 输出是纯视频，未受影响。

- 已 patch 外部 `analyze.py`：packet 增加 `stream_index`，只累计 video stream；
- 当前 `REPORT_original.md` 的 product bpp 列应视为**旧口径**；
- 修正后的 product 数据见 `metrics_presets_video_corrected.csv`。

## 3. 修正后的产品四档基线

### S-Log3 10 s 语料（63 个成功输出/档）

| 档位 | 修正 video bpp | VMAF | VMAF p1 | 每 clip 墙钟 |
|---|---:|---:|---:|---:|
| UHQ | **0.0551** | 97.462 | 96.68 | 1148 s |
| HQ | **0.0274** | 96.172 | 95.22 | 193 s |
| SMALL | **0.0165** | 94.960 | 93.21 | 191 s |
| FAST | **0.0213** | 95.805 | 94.47 | 55 s |

### Standard 语料（28 个输出/档）

| 档位 | 修正 video bpp | VMAF | VMAF p1 | 每 clip 墙钟 |
|---|---:|---:|---:|---:|
| UHQ | **0.0684** | 98.963 | 97.70 | 2695 s |
| HQ | **0.0258** | 98.474 | 96.93 | 416 s |
| SMALL | **0.0077** | 97.159 | 94.87 | 381 s |
| FAST | **0.0108** | 97.836 | 95.78 | 104 s |

与 direct CRF 的交叉检查：

- S-Log3 product HQ ≈ direct HQ **CRF24**（bpp 0.0274 vs 0.0273，
  VMAF 96.17 vs 96.11）；
- standard product HQ ≈ direct HQ **CRF24**（bpp 0.0258 vs 0.0258，
  VMAF 98.47 vs 98.47）；
- 因此 product HQ 的 VBV 没有造成此前表面上的“码率翻倍”；旧 REPORT 的
  差异来自音频 packet 统计口径。

## 4. Direct CRF 曲线（HQ profile，video-only）

### S-Log3

| CRF | bpp | VMAF | VMAF p1 | 每 clip 墙钟 |
|---:|---:|---:|---:|---:|
| 14 | 0.1741 | 97.77 | 97.05 | 406 s |
| 16 | 0.1410 | 97.63 | 96.87 | 361 s |
| 18 | 0.0971 | 97.40 | 96.59 | 302 s |
| 20 | 0.0624 | 97.09 | 96.21 | 251 s |
| 22 | 0.0407 | 96.68 | 95.71 | 216 s |
| 24 | 0.0273 | 96.11 | 95.05 | 188 s |
| 26 | 0.0193 | 95.35 | 94.18 | 171 s |
| 28 | 0.0139 | 94.33 | 93.04 | 157 s |

### Standard

| CRF | bpp | VMAF | VMAF p1 | 每 clip 墙钟 |
|---:|---:|---:|---:|---:|
| 16 | 0.1528 | 99.06 | 97.85 | 784 s |
| 18 | 0.1119 | 98.97 | 97.73 | 679 s |
| 20 | 0.0777 | 98.86 | 97.55 | 571 s |
| 22 | 0.0502 | 98.70 | 97.28 | 482 s |
| 24 | 0.0258 | 98.47 | 96.93 | 410 s |
| 26 | 0.0135 | 98.14 | 96.42 | 360 s |
| 28 | 0.0094 | 97.67 | 95.77 | 324 s |

观察：

- S-Log3 的 VMAF 对 CRF 下降的响应在高质段明显饱和：CRF14 也只有
  97.77，而 standard 在 CRF20 已有 98.86；
- 相同 CRF 下 S-Log3 的 bpp 不一定更高（CRF22/20 反而低于 standard），
  但 VMAF 低约 1.5–2.3 分；这是内容/源编码差异，不能简单用“提高码率”
  弥补；
- 产品 UHQ 在两条语料上都位于 direct CRF 曲线的高效侧：S-Log3 UHQ
  0.0551/97.46 优于 direct CRF20 0.0624/97.09；standard UHQ
  0.0684/98.96 优于 direct CRF20 0.0777/98.86。

## 5. S-Log3 参数变体（4 个 clip，HQ profile）

| variant | bpp | VMAF | VMAF p1 | 相对 base |
|---|---:|---:|---:|---|
| base_crf24 | 0.0366 | 96.69 | 95.44 | — |
| crf22 | 0.0519 | 97.22 | 96.11 | +0.53 VMAF / +42% bpp |
| aq3 | 0.0504 | 97.24 | 96.18 | +0.55 VMAF / +38% bpp |
| qpmax28 | 0.0419 | 96.97 | 95.88 | +0.28 VMAF / +14% bpp |
| psy_hi | 0.0442 | 96.84 | 95.63 | +0.15 VMAF / +21% bpp |
| qpmax32 | 0.0366 | 96.69 | 95.46 | 基本无变化 |
| sao_off | 0.0355 | 96.77 | 95.45 | +0.08 VMAF / −3% bpp |
| tune_grain | 0.0389 | 96.77 | 95.44 | +0.08 VMAF / +6% bpp |

结论：**降低 CRF 仍是主要质量杠杆**；`aq3` 与 `crf22` 接近，`qpmax28`
有小幅收益，`qpmax32` 无效果，`sao_off` 的 VMAF 微升但 PSNR 下降，均不足以
单独改变生产 profile。

## 6. 目标 bpp ABR

| target bpp | 实际 bpp | VMAF | VMAF p1 | 每 clip 墙钟 |
|---:|---:|---:|---:|---:|
| 0.03 | 0.0296 | 95.45 | 87.95 | 203 s |
| 0.05 | 0.0490 | 96.44 | 91.73 | 245 s |
| 0.08 | 0.0742 | 97.05 | 94.35 | 289 s |
| 0.12 | 0.1034 | 97.39 | 95.73 | 332 s |

与产品 HQ 对比：S-Log3 HQ 以 **0.0274 bpp** 达到 VMAF 96.17 / p1 **95.22**；
ABR 0.03 用 0.0296 bpp 只得 VMAF 95.45 / p1 **87.95**。低目标 bpp 的
ABR 尾部质量明显更差，**不建议用目标 bpp ABR 替代当前 CRF + 动态 VBV**。

## 7. 结论与下一步

### 当前结论

1. 产品四档的层级仍然成立：UHQ 质量最高、HQ 平衡、SMALL 最小、
   FAST 最快；没有明显档位错位。
2. 没有证据支持立即修改 CRF/psy/aq/qpmax/sao；参数扫描的收益都不足以
   覆盖 10 s / 1280 VMAF 的不确定性。
3. `analyze.py` 的 bpp 口径必须修正；当前 REPORT 的 product bpp 不能直接
   用于压缩效率结论。
4. C1635 的 4 个错误是 v0.9.21 产品基线问题，当前 v0.9.24.1 复测通过；
   矩阵错误不应归因到当前版本。
5. 目标 bpp ABR 不作为默认策略。

### 建议

1. 对 UHQ/HQ/SMALL/FAST 各选 1–2 个代表 clip，跑 **native 分辨率 VMAF**
   后再决定是否调整 profile；
2. 如需继续 S-Log3 调参，优先测试 `qpmax28`/`aq3` 与 CRF 的**组合**，
   而不是单独开关；
3. 修复后的 `analyze.py` 用于下一次矩阵；
4. 不基于本轮 1280/10 s 数据修改生产 x265 profile。

## 8. 证据

- `F:\x265-offline-matrix-20261123\matrix_runs\run_unattended\metrics.csv`
- `F:\x265-offline-matrix-20261123\matrix_runs\run_unattended\metrics_presets_video_corrected.csv`
- `F:\x265-offline-matrix-20261123\matrix_runs\run_unattended\REPORT.md`（旧 bpp 口径）
- 本仓库快照：[evidence/x265_offline_matrix_20261123/](evidence/x265_offline_matrix_20261123/)
- `analyze.py` 已 patch：packet `stream_index` + video-only 累计；备份
  `F:\x265-offline-matrix-20261123\analyze.py.pre-video-only-fix`。
