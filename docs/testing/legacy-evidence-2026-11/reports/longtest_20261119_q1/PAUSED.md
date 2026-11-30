# 2026-11-19 质量参数下调复测 — STOPPED

- 停止时间：2026-11-19 21:45（用户要求停止；22:00 截止无法完成）
- 原因：**18:48–21:44 机器进入睡眠**（q1 启动前未重新禁用睡眠），
  实际有效运行不足 30 分钟，完整测试无法完成。
- 测试进程：已全部停止（无 python/ffmpeg/NVENC/QSV 残留）

## 参数变更（已应用，未完成完整验证）

| 配置 | 原值 | 新值 |
|---|---|---|
| NVENC HEVC qvbr UHQ/HQ/SMALL/FAST | 23/25/28/26 | 22/24/27/25 |
| NVENC AV1 qvbr UHQ/HQ/SMALL/FAST | 26/30/38/34 | 25/29/37/33 |
| x265 crf UHQ/HQ/SMALL/FAST | 21/23/25/24 | 20/22/24/23 |

- 原配置备份：`work/param_backup_20261119_quality/`（3 个 JSON + SHA256 MANIFEST）
- 注意：参数已留在新值；如需回退，从备份恢复。

## 已完成输出

| 项 | 状态 |
|---|---|
| nvenc_fast | 7 输出，rc=0（13.1 min） |
| nvenc-av1_fast | 7 输出，rc=0（14.1 min） |
| nvenc_hq | 部分输出（2 条 + 中断） |
| x265 HQ | 部分输出（2 条 + .part） |
| 其余 NVENC/x265 cells | 未完成 |

## 未完成

- NVENC hq/small/uhq + nvenc-av1 hq/small/uhq；
- x265 HQ 完整、FAST、SMALL；
- 指标分析、报告、归档。

## 续跑注意

1. 先禁用睡眠并启动 keep-awake；
2. 从 `work/hw4k_matrix_20261119_q1` 与 `work/sw4k_matrix_20261119_q1` 的 state 续跑（driver 会跳过已完成键）；
3. 先清理中断的 `runs/hq/*` 与 `.part`，避免混入旧产物；
4. 截止时间需要重新确认。
