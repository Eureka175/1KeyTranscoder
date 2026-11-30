# 2026-11-19 全矩阵测试（已暂停，报告已补）

- 状态：编码矩阵完成（08:00–17:26），报告/归档已补齐
- 计划：`docs/plans/long-test-20261119.md`
- 报告：`work/longtest_20261119/REPORT.md`
- 归档：`docs/evaluation/4k-encoder-eval-2026-11-19/`
- 暂停记录：`work/longtest_20261119/PAUSED.md`

## 结果

| 项 | 结果 |
|---|---|
| unit | 1131 PASS / 2 FAIL（testsets 语料缺失） |
| 硬件 | 16 cells / 112 输出 / 3h34m，全 rc=0 |
| 软件 | x265 FAST/HQ/SMALL + SVT FAST/HQ/SMALL，42 输出，全 rc=0 |
| 对齐 | 18/18 PASS |
| 硬件复现性 | 与 11-18 最大码率差 0.057 Mbps，最大 VMAF 差 0.0052 |

## 未完成

- x265 UHQ 2×10s 样本
- 长片 C0070 / C0524
- 真实 Sony/DJI 保留 E2E（testsets 缺失）
- QSV 4:2:2 capable GPU 路径
