# 2026-11-19 质量参数下调复测（NVENC qvbr / x265 crf，-1）

- 备份：`work/param_backup_20261119_quality/`（nvenc.json / nvenc_av1.json / x265.json + SHA）
- 新值：
  - NVENC HEVC qvbr：UHQ 22 / HQ 24 / SMALL 27 / FAST 25
  - NVENC AV1 qvbr：UHQ 25 / HQ 29 / SMALL 37 / FAST 33
  - x265 crf：UHQ 20 / HQ 22 / SMALL 24 / FAST 23
- 范围：NVENC HEVC/AV1 4 挡 × 7 片段（56 输出）+ x265 HQ/FAST（14 输出）
- 截止：22:00
- 状态：进行中
