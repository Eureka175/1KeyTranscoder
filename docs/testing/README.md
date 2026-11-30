# 测试与过程文档（testing/）

本目录存放**可复现的测试过程、验收证据与性能基准**，与 `docs/release_notes_*.md`
（版本变更摘要）和 `docs/design/`（长期设计）区分开：

- `release_notes_*` 回答“这个版本改了什么、是否发布”；
- `design/` 回答“为什么这样设计、不变量是什么”；
- `testing/` 回答“怎么测的、测了什么、结果和证据在哪里”。

## 索引

| 文档 | 内容 |
|---|---|
| **[v0.9.24-verification-report.md](v0.9.24-verification-report.md)** | **v0.9.24 详细测试报告**：测试分层、full selftest、C1305/C1306 全片 remux、120 s 矩阵、连续长跑、真实批次、watchfolder、发布包 smoke、环境性失败、复现命令 |
| **[v0.9.24-speed-benchmark.md](v0.9.24-speed-benchmark.md)** | **v0.9.24 编码速度基准**：硬解 + GPU 色度/位深转换的 A/B 方法、原始耗时、提升倍率、适用档位、已知限制 |
| **[v0.9.24-gpu-align-optimization.md](v0.9.24-gpu-align-optimization.md)** | **长时音频对齐 GPU 优化 P0/P1**：分阶段 profiling、early long-take 去冗余、C1305 174.5→92.6 s、C1306 82.4 s、输出 SHA 不变 |
| **[v0.9.24-intel-igpu-opencl-hang-20261129.md](v0.9.24-intel-igpu-opencl-hang-20261129.md)** | **Intel Arc 140T OpenCL GPU HANG 事故**：probe 导致核显停止输出/整机冻结；iGPU 路径暂停，安全规则与证据 |
| **[v0.9.24-longtest-charts.md](v0.9.24-longtest-charts.md)** | **长测总体图表**：4K/1080p 编码速度热图、FAST 排名、批次/幂等/advanced/multihw 总览 |
| **[v0.9.24-longtest-20261128.md](v0.9.24-longtest-20261128.md)** | **2026-11-28 长测**：完整 53 文件批次（172.6 min/53 输出/0 失败）、幂等复跑、4K+1080p 全编码器速度矩阵、GPU 格式转换、watchfolder 多波次/Ctrl+Break、全片 advanced Gyroflow |
| [evidence/README.md](evidence/README.md) | 本目录内证据文件说明（摘要 JSON/log；大体量媒体与 channel_sync JSON 仍保留在 `work/v0924_notes/`） |
| [archive/README.md](archive/README.md) | 历史原始过程记录：`v0.9.24-final-report-raw.md`、`v0.9.24-open-questions-raw.md` |
| [legacy-evidence-2026-11/README.md](legacy-evidence-2026-11/README.md) | 2026-11 历史测试/评估摘要证据（唯一报告、metrics、matrix、chart、精选日志） |

相关但不在本目录的文档：

- [../release_notes_v0.9.24.md](../release_notes_v0.9.24.md) — 版本变更摘要与升级提示
- [../watchfolder.md](../watchfolder.md) — watchfolder 设计、配置与测试说明
- [../design/architecture.md](../design/architecture.md) — 端到端架构与“硬件编码不回退软件编码”等不变量
- [../evaluation/4k-encoder-eval-2026-11-16/](../evaluation/4k-encoder-eval-2026-11-16/) — 更早的 4K 编码器评估归档

## 测试约定

1. **分级执行**：`tests/full_autotest.py --level unit|toolchain|full`；
   L1 纯逻辑、L2 工具链探测、L3 真实管线/故障注入。
2. **不伪造 PASS**：缺少 `testsets/` 或 E: 夹具时记 FAIL/SKIPPED 并写明原因，
   不做“跳过即通过”。
3. **输出可清理**：全片/批次产物放在 `work/` 下，验收完成后删除大媒体，
   保留 JSON/log 证据；当前证据索引见 [evidence/README.md](evidence/README.md)。
4. **硬件路径不等同于硬件编码**：解码/格式转换允许软件回退；一旦选定硬件
   编码器，不在轨道内静默改用 x265（详见 architecture §2.1）。
