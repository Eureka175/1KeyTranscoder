# 2026-11-22 完整测试 PAUSED

- 暂停时间：2026-11-22 17:11（用户要求暂停）
- 所有测试进程已停止；未删除任何文件

## 已完成

| 项 | 结果 |
|---|---|
| L3 full autotest | **1399 PASS / 12 FAIL**，12 项全部为 testsets 缺失（真实 Sony/A7M4/A7M5/DJI 语料） |
| 全格式对齐 | **18/18 PASS** |
| 外录 11 成品审计 | 11/11 输出格式/时长正常；源目录已不存在，使用 preprobe 元数据对比 |
| 多任务 dashboard/logs | 3 任务 jobs=2：started 不同、queue/elapsed 正确；无 nvencc.log 残留 |
| 失败路径 | 失败时保留 `.1ktwork/<job>/encode.nvencc.log`，输出目录无原始日志 |
| QP 范围标定 | 生产 qvbr 下 QP 由 qp_min 决定，qp_max 不触发；当前设置可保留 |
| 最新硬件矩阵 | 已跑完 fast 4 档 + hq 前 2 档（6/16 cells，42 输出），暂停于 `nvenc-av1_hq` |

## 未完成

- 最新硬件矩阵剩余 10 cells（HQ 后 2、SMALL 4、UHQ 4）
- 格式边界测试（4:4:4 / 4:2:2 / 12-bit / mono；源已生成在 `work/format_edge_20261122/src`）
- 室内噪点 UHQ +3/+4 校准
- 真实 Sony/DJI E2E、长片 C0070、QSV 4:2:2（仍 BLOCKED）

## 相关路径

- 最新矩阵：`work/hw4k_matrix_20261122_final/`
- 全 L3：`work/autotest_full_20261122.log`
- 对齐：`work/alignment_matrix_20261122_full/matrix.json`
- 外录审计：`work/external_batch_audit_20261122/REPORT.md`
- QP：`work/qp_calibration/REPORT.md`
- 当前包：`K:\1KeyTranscoder-v0.9.18-win64-selfcontained.zip`
