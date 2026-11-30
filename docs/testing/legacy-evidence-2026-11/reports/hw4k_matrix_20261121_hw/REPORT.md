# 4K 原生 硬件编码器全矩阵（30 s 多场景）

4 个硬件编码器 × UHQ/HQ/SMALL/FAST × 7 条 30 s 只读切片（夜/昼/活动/室内噪点）。

## 测试素材（只读源切片，30 s）

| 片段 | 来源 | 分辨率 | 编码 | fps | 源码率 Mbps |
|---|---|---|---|---|---|
| day_action4_pov | 昼 | 3840×2880 | hevc/yuv420p10le | 29.97 | 112.0 |
| day_daily_canon | 昼 | 3840×2160 | h264/yuv420p | 29.97 | 100.2 |
| day_daily_sony | 昼 | 3840×2160 | hevc/yuv420p10le | 59.97 | 150.4 |
| event_sony_422 | 昼 | 3840×2160 | h264/yuv422p10le | 50.03 | 201.4 |
| indoor_static_noisy_20261117_30s | 昼 | 3840×2160 | hevc/yuv420p10le | 59.94 | 45.0 |
| night_action4_pov | 夜 | 3840×2880 | hevc/yuv420p10le | 29.97 | 66.1 |
| night_dance_iso | 夜 | 3840×2160 | hevc/yuv420p10le | 59.94 | 75.1 |

### 解码路径与编码格式（重要）

| 片段 | 软件解码回退的编码器 | 原因/说明 |
|---|---|---|

* Action4 两条片段（30 fps HEVC）全程硬件解码；其余 5 条片段在 4 个硬件编码器上都退到软件解码。
* QSV 对 `event_sony_422`（H.264 4:2:2 10-bit）编码时降为 4:2:0/10；NVENC HEVC 保留 4:2:2/10。
* `day_daily_canon` 是 8-bit H.264 源：NVENC/QSV 的 HEVC 输出为 4:2:0/8。
* 因此**速度横向比较以 Action4 两条硬解片段为准**；其余片段的速度受软件解码限制，不能代表编码器本身。

## day_action4_pov

| Encoder | UHQ | HQ | SMALL | FAST |
|---|---|---|---|---|
| NVENC HEVC | 49.3 Mb / VMAF 99.98 / 10 fps | 37.0 Mb / VMAF 99.96 / 10 fps | 22.7 Mb / VMAF 99.92 / 11 fps | 30.3 Mb / VMAF 99.96 / 9 fps |
| QSV HEVC | 48.4 Mb / VMAF 99.98 / 12 fps | 39.9 Mb / VMAF 99.96 / 12 fps | 26.6 Mb / VMAF 99.91 / 14 fps | 37.5 Mb / VMAF 99.96 / 14 fps |
| NVENC AV1 | 44.6 Mb / VMAF 99.99 / 8 fps | 34.0 Mb / VMAF 99.94 / 10 fps | 15.8 Mb / VMAF 99.79 / 12 fps | 25.7 Mb / VMAF 99.94 / 11 fps |
| QSV AV1 | 77.7 Mb / VMAF 99.99 / 7 fps | 41.9 Mb / VMAF 99.96 / 8 fps | 12.3 Mb / VMAF 99.31 / 12 fps | 21.7 Mb / VMAF 99.77 / 11 fps |

## day_daily_canon

| Encoder | UHQ | HQ | SMALL | FAST |
|---|---|---|---|---|
| NVENC HEVC | 31.1 Mb / VMAF 99.80 / 9 fps | 22.7 Mb / VMAF 99.74 / 9 fps | 14.0 Mb / VMAF 99.66 / 9 fps | 18.6 Mb / VMAF 99.73 / 15 fps |
| QSV HEVC | 20.4 Mb / VMAF 99.70 / 10 fps | 16.4 Mb / VMAF 99.64 / 10 fps | 11.0 Mb / VMAF 99.47 / 11 fps | 14.7 Mb / VMAF 99.59 / 13 fps |
| NVENC AV1 | 28.6 Mb / VMAF 99.84 / 9 fps | 20.2 Mb / VMAF 99.70 / 12 fps | 8.5 Mb / VMAF 99.41 / 14 fps | 13.7 Mb / VMAF 99.63 / 14 fps |
| QSV AV1 | 33.8 Mb / VMAF 99.76 / 8 fps | 15.5 Mb / VMAF 99.57 / 9 fps | 5.5 Mb / VMAF 98.88 / 10 fps | 11.0 Mb / VMAF 99.40 / 11 fps |

## day_daily_sony

| Encoder | UHQ | HQ | SMALL | FAST |
|---|---|---|---|---|
| NVENC HEVC | 23.6 Mb / VMAF 99.15 / 10 fps | 17.7 Mb / VMAF 99.03 / 10 fps | 12.2 Mb / VMAF 98.84 / 10 fps | 16.1 Mb / VMAF 99.01 / 16 fps |
| QSV HEVC | 15.2 Mb / VMAF 98.99 / 15 fps | 13.0 Mb / VMAF 98.89 / 15 fps | 9.7 Mb / VMAF 98.61 / 16 fps | 12.4 Mb / VMAF 98.81 / 18 fps |
| NVENC AV1 | 24.4 Mb / VMAF 99.29 / 10 fps | 20.7 Mb / VMAF 99.19 / 15 fps | 9.9 Mb / VMAF 98.87 / 17 fps | 14.2 Mb / VMAF 99.09 / 16 fps |
| QSV AV1 | 22.1 Mb / VMAF 98.99 / 11 fps | 13.1 Mb / VMAF 98.66 / 12 fps | 6.0 Mb / VMAF 97.43 / 13 fps | 9.4 Mb / VMAF 98.37 / 15 fps |

## event_sony_422

| Encoder | UHQ | HQ | SMALL | FAST |
|---|---|---|---|---|
| NVENC HEVC | 32.8 Mb / VMAF 99.10 / 10 fps | 21.8 Mb / VMAF 99.03 / 10 fps | 13.6 Mb / VMAF 98.67 / 9 fps | 19.5 Mb / VMAF 98.79 / 14 fps |
| QSV HEVC | 13.1 Mb / VMAF 99.00 / 36 fps | 10.4 Mb / VMAF 98.96 / 36 fps | 7.2 Mb / VMAF 98.84 / 36 fps | 9.0 Mb / VMAF 98.92 / 56 fps |
| NVENC AV1 | 24.4 Mb / VMAF 99.14 / 10 fps | 23.8 Mb / VMAF 99.04 / 14 fps | 8.1 Mb / VMAF 98.87 / 17 fps | 13.0 Mb / VMAF 99.01 / 17 fps |
| QSV AV1 | 32.2 Mb / VMAF 99.02 / 36 fps | 9.2 Mb / VMAF 98.77 / 36 fps | 3.5 Mb / VMAF 98.05 / 37 fps | 6.1 Mb / VMAF 98.58 / 52 fps |

## indoor_static_noisy_20261117_30s

| Encoder | UHQ | HQ | SMALL | FAST |
|---|---|---|---|---|
| NVENC HEVC | 44.7 Mb / VMAF 97.00 / 10 fps | 25.2 Mb / VMAF 96.76 / 10 fps | 3.7 Mb / VMAF 96.30 / 10 fps | 13.3 Mb / VMAF 96.64 / 18 fps |
| QSV HEVC | 32.9 Mb / VMAF 96.78 / 14 fps | 22.0 Mb / VMAF 96.58 / 14 fps | 3.1 Mb / VMAF 95.93 / 17 fps | 16.7 Mb / VMAF 96.39 / 20 fps |
| NVENC AV1 | 45.4 Mb / VMAF 97.14 / 10 fps | 32.3 Mb / VMAF 96.76 / 14 fps | 6.9 Mb / VMAF 96.22 / 18 fps | 18.9 Mb / VMAF 96.64 / 17 fps |
| QSV AV1 | 46.4 Mb / VMAF 96.94 / 10 fps | 11.5 Mb / VMAF 96.36 / 12 fps | 1.4 Mb / VMAF 95.46 / 14 fps | 6.5 Mb / VMAF 96.16 / 17 fps |

## night_action4_pov

| Encoder | UHQ | HQ | SMALL | FAST |
|---|---|---|---|---|
| NVENC HEVC | 26.5 Mb / VMAF 99.93 / 12 fps | 20.6 Mb / VMAF 99.87 / 12 fps | 13.7 Mb / VMAF 99.64 / 12 fps | 18.0 Mb / VMAF 99.77 / 17 fps |
| QSV HEVC | 18.4 Mb / VMAF 99.83 / 15 fps | 16.0 Mb / VMAF 99.76 / 16 fps | 11.8 Mb / VMAF 99.48 / 16 fps | 15.3 Mb / VMAF 99.70 / 20 fps |
| NVENC AV1 | 27.4 Mb / VMAF 99.94 / 10 fps | 26.2 Mb / VMAF 99.95 / 12 fps | 12.9 Mb / VMAF 99.75 / 14 fps | 17.8 Mb / VMAF 99.91 / 14 fps |
| QSV AV1 | 24.6 Mb / VMAF 99.88 / 9 fps | 14.9 Mb / VMAF 99.64 / 10 fps | 5.8 Mb / VMAF 97.49 / 12 fps | 8.8 Mb / VMAF 98.55 / 13 fps |

## night_dance_iso

| Encoder | UHQ | HQ | SMALL | FAST |
|---|---|---|---|---|
| NVENC HEVC | 56.5 Mb / VMAF 96.16 / 10 fps | 39.3 Mb / VMAF 95.70 / 10 fps | 16.9 Mb / VMAF 95.01 / 10 fps | 29.6 Mb / VMAF 95.55 / 16 fps |
| QSV HEVC | 31.9 Mb / VMAF 95.21 / 14 fps | 20.9 Mb / VMAF 94.72 / 15 fps | 10.9 Mb / VMAF 94.03 / 16 fps | 20.4 Mb / VMAF 94.58 / 19 fps |
| NVENC AV1 | 61.2 Mb / VMAF 96.45 / 10 fps | 35.5 Mb / VMAF 95.45 / 14 fps | 10.8 Mb / VMAF 94.25 / 17 fps | 22.7 Mb / VMAF 95.03 / 16 fps |
| QSV AV1 | 61.9 Mb / VMAF 96.15 / 10 fps | 23.1 Mb / VMAF 94.89 / 12 fps | 5.2 Mb / VMAF 92.80 / 13 fps | 13.9 Mb / VMAF 94.21 / 15 fps |

## 全片段平均（码率 / VMAF / pipeline fps）

| Encoder | Preset | 视频 Mbps | VMAF | PSNR | SSIM | pipeline fps | encoder fps |
|---|---|---|---|---|---|---|---|
| NVENC HEVC | UHQ | 37.79 | 98.734 | 46.28 | 0.98631 | 9.9 | 22.1 |
| NVENC HEVC | HQ | 26.33 | 98.585 | 45.43 | 0.98377 | 10.3 | 22.1 |
| NVENC HEVC | SMALL | 13.83 | 98.291 | 44.35 | 0.97999 | 10.0 | 18.9 |
| NVENC HEVC | FAST | 20.78 | 98.491 | 45.05 | 0.98248 | 15.0 | 30.0 |
| QSV HEVC | UHQ | 25.76 | 98.498 | 45.23 | 0.98373 | 16.6 | 47.4 |
| QSV HEVC | HQ | 19.78 | 98.357 | 44.71 | 0.98195 | 17.0 | 47.7 |
| QSV HEVC | SMALL | 11.47 | 98.037 | 43.78 | 0.97851 | 17.9 | 47.7 |
| QSV HEVC | FAST | 17.99 | 98.279 | 44.46 | 0.98118 | 22.6 | 76.3 |
| NVENC AV1 | UHQ | 36.57 | 98.825 | 46.79 | 0.98789 | 9.5 | 28.4 |
| NVENC AV1 | HQ | 27.54 | 98.577 | 45.82 | 0.98539 | 13.3 | 64.3 |
| NVENC AV1 | SMALL | 10.42 | 98.165 | 43.89 | 0.97875 | 15.6 | 61.9 |
| NVENC AV1 | FAST | 17.98 | 98.463 | 44.95 | 0.98229 | 15.2 | 93.1 |
| QSV AV1 | UHQ | 42.67 | 98.677 | 46.59 | 0.98739 | 13.1 | 46.9 |
| QSV AV1 | HQ | 18.45 | 98.265 | 44.80 | 0.98201 | 14.1 | 45.5 |
| QSV AV1 | SMALL | 5.66 | 97.060 | 42.42 | 0.97321 | 15.8 | 47.7 |
| QSV AV1 | FAST | 11.08 | 97.863 | 43.67 | 0.97862 | 19.1 | 77.8 |

## 纯硬解速度（仅 Action4 夜/昼 POV，avhw）

| Encoder | Preset | pipeline fps | encoder fps |
|---|---|---|---|
| NVENC HEVC | UHQ | 10.9 | 22.1 |
| NVENC HEVC | HQ | 11.4 | 22.1 |
| NVENC HEVC | SMALL | 11.4 | 18.9 |
| NVENC HEVC | FAST | 12.9 | 30.0 |
| QSV HEVC | UHQ | 13.4 | 47.4 |
| QSV HEVC | HQ | 14.1 | 47.7 |
| QSV HEVC | SMALL | 14.9 | 47.7 |
| QSV HEVC | FAST | 16.6 | 76.3 |
| NVENC AV1 | UHQ | 9.0 | 28.4 |
| NVENC AV1 | HQ | 11.4 | 64.3 |
| NVENC AV1 | SMALL | 13.3 | 61.9 |
| NVENC AV1 | FAST | 12.8 | 93.1 |
| QSV AV1 | UHQ | 8.1 | 46.9 |
| QSV AV1 | HQ | 9.1 | 45.5 |
| QSV AV1 | SMALL | 11.6 | 47.7 |
| QSV AV1 | FAST | 12.2 | 77.8 |

## 夜景 vs 白天（全片段平均）

| Encoder | Preset | 夜 Mbps/VMAF | 昼 Mbps/VMAF |
|---|---|---|---|
| NVENC HEVC | UHQ | 41.5/98.04 | 36.3/99.01 |
| NVENC HEVC | HQ | 29.9/97.79 | 24.9/98.90 |
| NVENC HEVC | SMALL | 15.3/97.33 | 13.2/98.68 |
| NVENC HEVC | FAST | 23.8/97.66 | 19.6/98.82 |
| QSV HEVC | UHQ | 25.2/97.52 | 26.0/98.89 |
| QSV HEVC | HQ | 18.4/97.24 | 20.3/98.80 |
| QSV HEVC | SMALL | 11.4/96.75 | 11.5/98.55 |
| QSV HEVC | FAST | 17.8/97.14 | 18.1/98.73 |
| NVENC AV1 | UHQ | 44.3/98.19 | 33.5/99.08 |
| NVENC AV1 | HQ | 30.9/97.70 | 26.2/98.93 |
| NVENC AV1 | SMALL | 11.8/97.00 | 9.8/98.63 |
| NVENC AV1 | FAST | 20.2/97.47 | 17.1/98.86 |
| QSV AV1 | UHQ | 43.2/98.02 | 42.4/98.94 |
| QSV AV1 | HQ | 19.0/97.27 | 18.2/98.66 |
| QSV AV1 | SMALL | 5.5/95.15 | 5.7/97.83 |
| QSV AV1 | FAST | 11.4/96.38 | 10.9/98.46 |

## 码率控制撞墙（均值/峰值 vs cap）

按片段计算后汇总；判定看**任一片段**是否贴 cap。

| Encoder | Preset | 平均 mean/cap | 最高 mean/cap | 最高 p95/cap | 最高峰值/cap | 撞墙片段数 | 判定 |
|---|---|---|---|---|---|---|---|
| NVENC HEVC | UHQ | 55% | 99% | 104% | 105% | 2 | 撞墙 |
| NVENC HEVC | HQ | 46% | 68% | 82% | 82% | 0 | 接近 |
| NVENC HEVC | SMALL | 36% | 67% | 83% | 85% | 0 | 接近 |
| NVENC HEVC | FAST | 42% | 68% | 80% | 86% | 0 | 接近 |
| QSV HEVC | UHQ | 26% | 48% | 64% | 67% | 0 | 未撞 |
| QSV HEVC | HQ | 25% | 50% | 67% | 70% | 0 | 未撞 |
| QSV HEVC | SMALL | 29% | 66% | 93% | 93% | 0 | 接近 |
| QSV HEVC | FAST | 30% | 62% | 83% | 90% | 0 | 接近 |
| NVENC AV1 | UHQ | 54% | 100% | 121% | 123% | 2 | 撞墙 |
| NVENC AV1 | HQ | 48% | 72% | 81% | 83% | 0 | 接近 |
| NVENC AV1 | SMALL | 27% | 47% | 61% | 63% | 0 | 未撞 |
| NVENC AV1 | FAST | 37% | 57% | 68% | 70% | 0 | 未撞 |
| QSV AV1 | UHQ | 42% | 78% | 112% | 125% | 0 | 接近 |
| QSV AV1 | HQ | 23% | 52% | 82% | 94% | 0 | 未撞 |
| QSV AV1 | SMALL | 14% | 31% | 44% | 53% | 0 | 未撞 |
| QSV AV1 | FAST | 18% | 36% | 55% | 64% | 0 | 未撞 |

撞墙明细（mean/cap≥80%）：

* indoor_static_noisy_20261117_30s / NVENC AV1 / UHQ: mean 100% / p95 121% / peak 123%
* indoor_static_noisy_20261117_30s / NVENC HEVC / UHQ: mean 99% / p95 104% / peak 105%
* night_dance_iso / NVENC AV1 / UHQ: mean 94% / p95 116% / peak 119%
* night_dance_iso / NVENC HEVC / UHQ: mean 87% / p95 101% / peak 103%

## 主要发现

* UHQ 全片段平均 VMAF 最高：NVENC AV1 (98.825)；最低：QSV HEVC (98.498)。
* HQ 全片段平均 VMAF 最高：NVENC HEVC (98.585)；最低：QSV AV1 (98.265)。
* SMALL 全片段平均 VMAF 最高：NVENC HEVC (98.291)；最低：QSV AV1 (97.060)。
* FAST 全片段平均 VMAF 最高：NVENC HEVC (98.491)；最低：QSV AV1 (97.863)。
* UHQ 全片段平均码率最低：QSV HEVC (25.8 Mbps)；最高：QSV AV1 (42.7 Mbps)。
* HQ 全片段平均码率最低：QSV AV1 (18.5 Mbps)；最高：NVENC AV1 (27.5 Mbps)。
* SMALL 全片段平均码率最低：QSV AV1 (5.7 Mbps)；最高：NVENC HEVC (13.8 Mbps)。
* FAST 全片段平均码率最低：QSV AV1 (11.1 Mbps)；最高：NVENC HEVC (20.8 Mbps)。
* NVENC HQ：AV1 相对 HEVC 码率 105%，VMAF 98.577 vs 98.585。
* HQ：QSV HEVC 相对 NVENC HEVC 码率 75%，VMAF 98.357 vs 98.585。
* 按片段 mean/cap≥80% 的格子共 4 个。
  * indoor_static_noisy_20261117_30s / nvenc-av1 / uhq: mean/cap≈100%，p95/cap≈121%，peak/cap≈123%
  * indoor_static_noisy_20261117_30s / nvenc / uhq: mean/cap≈99%，p95/cap≈104%，peak/cap≈105%
  * night_dance_iso / nvenc-av1 / uhq: mean/cap≈94%，p95/cap≈116%，peak/cap≈119%
  * night_dance_iso / nvenc / uhq: mean/cap≈87%，p95/cap≈101%，peak/cap≈103%

## 图表

![aggregate](charts/aggregate_rate_quality.png)
![by clip](charts/vmaf_by_clip.png)

## 方法学与限制

* 7 条 30 s 只读切片：Action4 夜 POV、舞团夜高 ISO、Action4 昼 POV、202610 白天（Sony 10-bit / Canon 8-bit）、I:2026.09.24 活动（Sony 4:2:2 10-bit）、室内静态高噪点 rec709（20261117）。
* 4 硬件编码器 × 4 挡位；每作业一次处理 7 条片段。
* 画质：全片段（30 s）VMAF/PSNR/SSIM，1280 宽等比缩放，硬件解码。
* 码率：仅视频包；cap 来自 1kt 产品日志（NVENC 动态 VBV、QSV 静态表）。
* 速度：encoder fps 来自编码器自身日志；pipeline fps 含探测/复核/封装开销。
* 片段来自真实素材的不同卷/相机；分辨率/编码/fps 不同（4:3 与 16:9、8/10-bit、4:2:2），横向比较以“同片段内相对排序”为主。
* 本矩阵只覆盖硬件编码器；x265/SVT-AV1 软件编码另测（4K 软件极慢）。

