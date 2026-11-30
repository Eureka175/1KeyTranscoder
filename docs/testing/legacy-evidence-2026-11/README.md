# 历史测试证据（2026-11）

本目录是从 `work/_to_review_20261128/` 清理时，抢救出的**唯一、未在其他文档中
重复**的测试/评估摘要证据。大量媒体、每次运行的原始日志与已存在于
`docs/evaluation/` 的重复图表**未保留**，以控制仓库体积。

当前版本结论仍以：

- [../v0.9.24-verification-report.md](../v0.9.24-verification-report.md)
- [../v0.9.24-speed-benchmark.md](../v0.9.24-speed-benchmark.md)

为准；本目录的报告是历史过程材料，数字/结论可能被后续运行覆盖。

## 内容

| 子目录 | 内容 |
|---|---|
| `reports/` | 历史测试/评估报告（26 个唯一 `.md`，含 `REPORT_4K_EVALUATION.md`、fulltest、longtest、software_eval、format_edge、hardware_test、qp_calibration 等） |
| `metrics/` | 与报告配套的 `metrics.json/csv`（15 个，约 480 KB），含 4K/软件编码矩阵数据 |
| `matrices/` | 对齐/长镜头矩阵 `matrix.json`（5 个） |
| `jsonl/` | 连续长跑/矩阵状态 JSONL（7 个） |
| `charts/` | 未在 `docs/evaluation/` 重复的小图表（4 个，约 260 KB） |
| `metadata/` | 元数据测试样本 `nrtm_c1727.xml`、`street_diso.xml` |
| `json/` | dashboard 修复、NVENC level61 失败、线程数对比、真实 Sony 2ch 批量 remux 汇总 |
| `logs/` | 精选的历史构建/验证/回归日志（37 个；不含每次运行的 1951 个原始日志） |
| `preservation-moves.json` | 本次清理的完整移动清单（含来源/目标、跳过重复文件、被移动的大图） |

## 清理原则

- 文件内容与 `docs/` 中已有文件 **SHA256 相同 → 跳过**（共 49 个重复文件）；
- 纯媒体/编码输出、`dashboard.json`/`failed_files.json` 等每次运行临时 JSON、
  `__pycache__`、旧包解压目录、旧发布 zip → 不保留；
- 4 张大尺寸原始帧图（`log3_probe`、`qp_calibration`，约 62 MB）因属于
  质量检查视觉证据，保留在 `work/v0924_notes/visual_evidence/`（不放入 docs）；
- `work/v0924_notes/full_evidence/`、`continuous/` 与 `p0_evidence/` 已恢复/保留，
  作为可复核原始证据；本目录只放摘要级文档。

## 清理结果（2026-11-28）

- 原 `work/_to_review_20261128/` 共 218 个顶层条目，整目录已删除；
- 删除实际释放 **85.58 GB**（大量文件是指向源素材的硬链接，删除不重复占空间）；
- 目录删除耗时约 4.5 秒；删除后 `work/` 仅保留 `v0924_notes/`；
- 完整结果见 [cleanup-summary.json](cleanup-summary.json)。

本目录内容来自一次一次性清理，不保证可独立复跑；需要复跑时使用测试报告中的
命令和当前仓库代码。
