# 测试证据（evidence/）

本目录只保存**体积小、可复核**的摘要证据，避免把十几 GiB 的媒体输出纳入仓库。

| 文件 | 说明 |
|---|---|
| `full_selftest/autotest_report.json` / `.md` | 2026-11-28 full selftest 的完整 1474/12 报告（原始项级结果） |
| `v0924_matrix/20261125_225151/` | 120 s remux 矩阵 6 个 case 的 `remux_report.json` + `run.log` |
| `v0924_full_evidence/` | 从原始 full_evidence 复制的小摘要：`dji_accept.json`、`determinism_mdat.json` |
| `longtest_20261128/` | 2026-11-28 长测证据：53 文件批次、4K/1080p 矩阵、转换检查、watchfolder soak、advanced 成功与 multihw 失败 |
| `../legacy-evidence-2026-11/` | 2026-11 历史测试/评估摘要（报告、metrics、matrix、chart、精选日志） |

| `P0_full_selftest_summary.json` | 2026-11-28 full selftest 汇总（1474/12、耗时、12 条环境失败名） |
| `P0_batch10.json` | 10 文件真实批次：文件数、耗时、输出字节、参数 |
| `C1305_determinism.json` / `C1306_determinism.json` | 两次全片 remux SHA256/字节数/确定性判定 |
| `C1305_verify1.log` / `C1306_verify1.log` | 独立 verify 的 21/21 PASS 摘要 |
| `C1305_remux_report.json` / `C1306_remux_report.json` | remux 阶段报告（结构/校验/同步状态） |
| `full_verify_C1305.json` / `full_verify_C1306.json` | 独立校验原始 JSON |
| `P0_pkg_build.log` / `P0_pkg_verify.log` | dev 包构建与 64/65 校验记录 |
| `P0_t10_final.log` | 更新后的 t10_plumbing（config-based watchfolder）输出 |
| `P0_watch_startbat.log` | 真实 start.bat 投放验收日志 |

## 未复制到本目录的原始证据

以下内容较大，保留在 `work/v0924_notes/p0_evidence/`，需要时再取：

- `C1305_channel_sync.json` / `C1306_channel_sync.json`（约 2 MB/个）；
- `full_evidence/`（含 25 MB `dji_remux_report.json`）与 `continuous/` 完整原始日志；
- 质量检查视觉帧图（`visual_evidence/`，约 62 MB）。

`work/` 属于本地实验区（gitignored）；本目录的摘要用于长期追踪，
大媒体输出在验收后已删除。
