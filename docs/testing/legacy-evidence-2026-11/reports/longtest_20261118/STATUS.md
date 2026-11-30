# 长程测试运行状态（2026-11-18）

- 启动：2026-11-18 09:43
- 计划：docs/plans/long-test-20261118.md（按启动时间顺延）
- 目标截止：20:00

## 结果

| 项 | 结果 |
|---|---|
| unit selftest | 1131 PASS / 2 FAIL（testsets 语料缺失的环境性 FAIL） |
| 对齐矩阵 | 18/18 PASS（6 编码器 × 3 源 × FAST） |
| 硬件矩阵 | 16 cells / 112 输出 / 216.4 min，全 rc=0 |
| 软件矩阵 | x265 FAST/HQ（14 输出）+ SVT FAST/HQ/SMALL（21 输出），全 rc=0 |
| 总报告 | work/REPORT_4K_EVALUATION_20261118.md |
| 长测报告 | work/longtest_20261118/REPORT.md |
| 归档 | docs/evaluation/4k-encoder-eval-2026-11-18/（SHA256 18/18 通过） |

## 备注

- 参数备份：work/param_backup_20261118/（9 个 JSON + SHA256）。
- 真实 Sony/DJI 保留 E2E 仍缺 testsets 语料，标 BLOCKED。
- x265 SMALL/UHQ、SVT UHQ 本轮未跑（4K 软件编码时间不可接受），历史测速见前报告。
