# 2026-11-20 q2 质量上调（+2）测试 — 运行中

- 窗口：10:17–12:30（原计划 08:30–12:30，实际启动晚，压缩范围）
- 参数：在原值基础上 **+2**（qvbr/CRF 上调，画质/码率下降）
  - NVENC HEVC qvbr：25/27/30/28
  - NVENC AV1 qvbr：28/32/40/36
  - x265 CRF：23/25/27/26
- 原值备份：`work/param_backup_20261120_original/`
- 本测试配置快照：`work/param_backup_20261120_q2/`
- 范围（压缩）：
  - NVENC HEVC/AV1 × UHQ/HQ/FAST × 7 片段（6 cells，42 输出）
  - x265 HQ × 3 硬片段（day_action4_pov / indoor_noisy / night_dance）
- 未做：校准、SMALL 挡、完整 x265/对齐（时间不足）
- 睡眠：已禁用 + keep-awake
