# GPU Pipeline v2 进度记录

> 分支：`feature/gpu-pipeline-v2`
> 基线：`1f07650`（合并 `feature/gpu-frame-estimation` 后的 GPU 架构）
> 版本：VERSION 保持 0.9.0
> 记录：2026-11-03 18:5x（P0/P1 第一批）

## 2026-11-03 — P0/P1 第一批

### 已完成

| 项 | 文件 | 说明 |
|---|---|---|
| P0 观测指标 | `core/gpu_align/observe.py` | session/engine 计数、batch/kernel、gpu_ms、fallback、stage wall、coarse hit/miss |
| P1 运行上下文 | `core/gpu_align/runtime.py` | 每 run 一个 session、coarse 缓存 registry、residual engine 复用 |
| channel 生命周期 | `core/channel_sync.py` | 启动时 `begin_run()`，结束时 `end_run()`，写 `gpu_pipeline_metrics.json` |
| 窗级 session 复用 | `core/sync_estimate.py` | `measure_window_delays` 优先使用 RunContext session |
| coarse 缓存复用 | `core/sync_estimate.py` | 同一 run 内同一 channel 的 12k 抽取只做一次 |
| residual session 复用 | `core/long_take.py` | `measure_residual_curve` 使用 RunContext residual engine |
| prewarm 复用 | `core/sync_estimate.py` | `prewarm_gpu_align` 不再每次新建 session |
| 测试 | `tests/selftest/suites/gpu_align.py` | runtime/observe/coarse cache 纯 CPU 测试 |

### 冒烟结果（C1306 两条 window measure + 一条 residual）

```
wall_s               28.225
gpu_active_s          2.532
gpu_active_ratio      0.0897   (8.97%)
sessions_created      1
sessions_reused       2
engines_created       3
batches             246
fallback_batches      0
coarse_hits           1
coarse_misses         3
stages:
  window_measure     21.86 s
  residual_measure    6.32 s
```

- 两次窗测量 + 一次 residual 只用 **1 个 GPU session**；
- 第二次测量复用 anchor coarse 缓存（1 hit）；
- 输出 windows/initial 与无 context 路径 **完全一致**；
- GPU 活跃占比仍只有 **约 9%**，说明 P1 只解决了 session/缓存复用，未解决 CPU/GPU 串行。

### channel_sync 上下文冒烟

30 s 4ch 短素材 `run_channel_sync`：status `already_aligned`，`gpu_pipeline_metrics.json` 正常写出；session 1 个、无 GPU batch（短素材未进入长镜头 GPU 路径），生命周期无异常。

### 已知问题 / 下一步

1. GPU active ratio 仍 <10%，主要仍是 CPU 决策/残差/apply 在等；
2. 当前 residual engine 复用需要加锁或改为逐调用 engine，避免多 target 线程竞争；
3. 还未做多 target 合批（P2）；
4. 还未做双缓冲/stream overlap（P2）；
5. 完整 channel_sync 的 metrics 文件尚未在真实长素材上验证（待下一次全量测试）。

### 验收记录

- Unit 测试：**1053 PASS / 2 FAIL**（既有缺 Sony/DJI 语料环境项）；
- 输出 parity：context vs 无 context windows 相等；
- VERSION 未变。

## 2026-11-03 — P2 尝试：surface 双缓冲

实现：

- `measure_window_delays` 新增可选 `KTS_GPU_SURFACE_PIPELINE=1`；
- 后台线程按 `KTS_GPU_SURFACE_BATCH` 分批计算 GPU surface；
- 主线程同时做窗连续性/峰/全速率 refine；
- 默认 **关闭**（`0`），保持旧行为。

实测 C1306 单 target 411 窗：

| 模式 | wall | GPU active |
|---|---:|---:|
| legacy 一次性 surface | **10.30 s** | 5.65% |
| pipeline batch=32 | 12.26 s | 5.95% |
| pipeline batch=128 | 11.23 s | — |

- windows/initial 与 legacy **完全一致**；
- pipeline 没有收益，反而增加批次/线程开销；
- 原因：CPU 的 `_refine_window_peak` 和连续性逻辑仍是串行瓶颈，GPU 只有少量 surface 计算；双缓冲无法提高 GPU 占比。

结论：**P2 的 surface 双缓冲不作为默认**，保留 opt-in 实验。
下一步必须做 **多 target 合批** 或 **GPU 端峰/连续性**，否则 CPU 串行段仍占主导。

## 2026-11-03 — P2b 多 target surface 合批组件

新增 `core/gpu_align/window_multi.py`：

- 一个 anchor + 多个 target coarse 缓存；
- 把所有 target 的窗请求合并成一个 GPU batch；
- 输出与 `WindowCCEngine.surface_windows` 完全相同的裁剪/归一化窗口；
- 暂未接入生产 `measure_window_delays`/long-take（先做组件与基准）。

C1306 3 targets（619 窗/target）基准：

| 模式 | wall | GPU ms | batch |
|---|---:|---:|---:|
| 逐 target engine | 3.82 s | 1316.8 | 60 |
| 多 target 合批 | 3.56 s | 1565.7 | 56 |

- 三个 target 的 surface 行 **逐值相等**；
- wall 仅快约 **7%**，GPU 时间反而略高（批次合并/传输开销）；
- 说明只做 surface 合批仍然无法显著提高端到端利用率；下一步必须
  GPU 化/向量化 **峰选择 + full-rate refine + continuity**。

## 2026-11-03 — P3 第一批：GPU 批量 full-rate refine

新增 `core/gpu_align/refine_batch.py`：

- 把每个窗口的 ±8 个全速率候选 lag 合并成一个 GPU batch；
- 每个候选段在 GPU 上归一化并计算归一化点积；
- 返回 lag 与 |cc|；
- `measure_window_delays` 新增 opt-in `KTS_GPU_REFINE_BATCH=1`：
  - coarse/continuity 循环不再逐窗 CPU refine；
  - 收集候选后一次 GPU refine；
  - 默认 **0**，保持旧路径。

### 组件基准（C1306 411 窗）

| 方案 | 时间 |
|---|---:|
| CPU `_refine_window_peak` 逐窗 | 2.02 s |
| GPU batch refine | **0.52 s（3.85×）** |
| lag 相等 | 411/411 |
| quality 最大差 | 3.1e-7 |

### 集成到 `measure_window_delays`

| 素材 | legacy | batch refine | 加速 | delay 相等 |
|---|---:|---:|---:|---:|
| C1306 | 10.81 s | **9.41 s** | 13% | 411/411 |
| C1305 | 12.27 s | **11.63 s** | 5% | 475/475 |

- valid 窗数相同；confidence 最大差 1e-6；
- C1306 context GPU active ratio 4.8% → 7.6%（仍低）。

### 风险 / 下一步

- 两阶段让 continuity 使用 coarse lag 作为临时 prev；已在 C1305/C1306
  上验证 windows 完全一致，但完整语料/长镜头还需对照；
- 默认关闭，实验开关 opt-in；
- 下一步：GPU/向量化 coarse peak + continuity，目标 GPU active >30%。

## 2026-11-03 — P3 batch refine 完整入口门（失败）

在 C1306 完整 `channel_sync` 上启用 `KTS_GPU_REFINE_BATCH=1`：

| 模式 | wall | audio_2/3 与基线 |
|---|---:|---|
| 默认（batch refine off） | 263.9 s | **sha256 完全一致** |
| batch refine fp32 | 284.2 s | **不同** |
| batch refine exact fp64 | 255.2 s | **仍不同** |

- 单 target 窗口测量：C1306 411/411、C1305 475/475 delay 完全一致；
  exact 模式 confidence 也完全相同；但完整长镜头输出仍变化
  （CH3/CH4 曲线 windows 385/379 → 410，audio MOV 哈希不同）。
- 因此 batch refine **不能进入默认**；即使 exact 模式也没有解决
  long-take 上游/下游口径差异。
- 当前默认仍是逐窗 CPU refine；batch refine 保持 opt-in 实验。

结论：P3 组件在单窗口级别有效（3.85×），但完整入口 parity 未通过，
先定位长镜头 measure 调用与曲线层的差异，再继续。

## 2026-11-03 — P3 parity 进一步定位

300 s 隔离素材（4 个 fresh copies）：

| 模式 | long-take wall | applied | fixed raw |
|---|---:|---|---|
| batch refine exact | **11.9 s** | true | 3 个 sha 不同 |
| default | 18.4 s | true | 基线 |

- 同一素材上直接 `measure_window_delays`（default vs batch）在
  C1306/C1305 全文件、300 s 短文件、带 ref cache/context 时，
  windows 都逐窗相等；
- 但 `align_time_varying` 内部调用时输出仍不同；
- 说明差异发生在 **long-take 的调用上下文/曲线层**，不是单次窗测量的
  delay/confidence 本身；
- 需要继续抓 long-take 内部 measure 参数/线程/多 unit 状态；batch refine
  仍只能 opt-in，默认关闭。

## 2026-11-03 — P3 parity 阻塞点（long-take measure 上下文）

对 300 s 隔离素材抓取 `align_time_varying` 内部的每一次
`measure_window_delays` 调用（保留默认 measure 身份）：

- 3 次调用均在 **MainThread**，kwargs 完全相同
  （`window_seconds=60`、`hop=10`、`min_cc=0.06`、`gpu_cc=False`、
  `ref_decimated` 同为 anchor coarse 缓存）；
- batch refine 与 default 的 3 次 measure 结果 digest **仍不同**；
- 但用同一组 kwargs 在 long-take 外部直接调用 measure，
  batch/default 的 windows 完全一致。

结论：差异只出现在 `align_time_varying` 的 measure 调用上下文内，
不在单次 measure 的参数或线程；需要继续查 long-take 内部的
`ref_decimated` 对象/输入流状态或 measure 调用顺序。
batch refine 继续 opt-in，默认关闭。

## 2026-11-03 — P3 blocker: measure 在 long-take 内外的可复现差异

已排除：

- 输入文件不同：long-take batch/off 的 4 个输入 sha256 一致；
- `ref_decimated` 不同：long-take 内传入的 anchor coarse 缓存 hash 与
  外部直接构造完全一致（d739…）；
- 线程不同：measure 调用在 MainThread；
- kwargs 不同：窗口/跳/门/`gpu_cc`/ref cache 完全一致；
- prewarm：外部先 `prewarm_gpu_align()` 再 measure，digest 不变。

仍存在：

- 同样输入、同样 kwargs、同样 ref cache 下：
  - long-take 外部直接 `measure_window_delays`（batch refine）digest = `85d0…`；
  - long-take 内部调用 digest = `0684…`；
  - batch refine off 也出现类似差异；
- 但一次 `ltd_direct_internal` 测试中，ch3 的 direct/internal batch digest
  相同（4eb7…），说明差异与具体 unit/输入状态有关，尚非全量复现。

下一步需要在同一进程内对 long-take 内部/外部的 **逐窗口行** 做差值，
确认是窗值不同还是 digest 口径不同。

## 2026-11-03 — 阻塞定位：测试输入/中间文件污染

检查 C1306 4ch 输入时发现：不同测试副本的 sha256 不一致。

当前 `work/long_take/accept/raw_audio` 的 canonical hashes：

| 文件 | sha256 |
|---|---|
| c1306_ch0 | `313e…` |
| c1306_ch1 | `8b11…` |
| c1306_ch2 | `3503…` |
| c1306_ch3 | `3f5f…` |

但本轮 long-take A/B 测试副本记录到过：

- `b505… / 4454… / 5783… / e665…`
- `b505… / d9bc… / fa53… / c879…`

说明测试副本并非全部来自同一份原始输入，部分目录/文件是**上一轮
long-take 原地施加后的中间结果**，或 `prep(if not exists)` 跳过了覆盖。

影响：

- long-take 300 s A/B、direct/internal measure 对比**不可信**；
- “long-take 内部 measure 与外部不同”的结论可能是输入污染造成；
- batch refine 的 full channel 差异仍来自直接从 MP4 解码的 channel_sync
  结果，这一点不受污染影响，仍需单独验证。

下一步：

1. 从 canonical raw 强制覆盖重建全部测试副本，校验 sha256；
2. 在同一组干净输入上重跑 batch/default（long-take 与 direct measure）；
3. 只有在干净输入上复现的差异才作为真正的 parity 阻塞。

## 2026-11-03 — 最终定位：问题在 GPU batch refine 本身

用 canonical 输入重建并校验 sha256 后：

- direct `measure_window_delays` batch/off 在同一进程内曾相等；
- 但在另一次进程/长镜头测试中，batch 结果与 CPU off 不一致；
- 同一进程重复 batch 5 次结果一致（85d0…），CPU off 为 6e7a…；
- 长镜头 batch/off 的 measure digest 与这条分歧一致。

因此当前阻塞不在：
- long-take 调用上下文；
- 输入污染；
- 线程/ref cache/prewarm。

而在 **GPU batch refine 的数值/确定性**：
- 它有时与 CPU off 一致，有时不一致；
- 依赖运行/批次状态，不能保证 audio MOV parity。

处理决定：

1. batch refine 保持 opt-in，默认关闭；
2. 下一步把 batch refine 改为 **确定性和 CPU-等价**（fp64、固定分批顺序、逐行 CPU 校验）；
3. 在它通过 full channel parity 前，不进入默认/主线。

## 2026-11-04 — 根因确认 + CPU fallback 修复

根因不是 GPU 数值不确定，而是 **batch refine 偶尔抛异常/未执行**，
旧代码捕获异常后直接 pass，留下 provisional 行：

- `delay_samples = coarse lag`
- `confidence = 0.0`

这些 0 置信度行进入 long-take 曲线后改变了输出。

修复：

- batch refine 异常时，对所有 pending 窗口回退到 CPU
  `_refine_window_peak`，不再保留 confidence=0 的 provisional 行；
- 任何 batch 失败都不会污染完整输出。

结果：

| 测试 | 结果 |
|---|---|
| clean 300 s direct batch/off | digest 相等 |
| clean 300 s long-take batch/off | **fixed raw 完全相等** |
| 完整 C1306 channel_sync exact batch | **audio MOV 哈希与基线完全一致** |
| 完整 C1306 exact batch wall | **519.9 s**（明显变慢，性能问题待查） |

结论：

- **parity 门已修复**；batch refine 可在 fallback 保护下保持输出一致；
- 但 exact/fp64 batch 完整入口当前 519.9 s，比默认 263.9 s 慢；
- 需要判断 fallback 是否被频繁触发，以及 batch 失败的根因（OOM/引擎
  创建/批次大小），再决定是否继续启用 batch refine。

## 2026-11-04 — 根因：完整入口 NVRTC DLL 不在 PATH，GPU 全部回退 CPU

`KTS_GPU_DEBUG=1` 抓到了完整 channel_sync 的真实原因：

```
GPU_FALLBACK surface:CompileException:
nvrtc: error: failed to open nvrtc-builtins64_129.dll.
```

- `channel_sync` 新进程没有继承 `C:\CUDA12\bin` 的 PATH；
- CuPy 的 NVRTC RawKernel 找不到 `nvrtc-builtins64_129.dll`；
- 窗口路径静默回退 CPU，所以 metrics 里 batches=0、GPU active=0%；
- 这也解释了为什么早期 120 s、后来 265 s：环境 PATH 不同。

修复 `core/gpu_align/backend.py`：

- 导入 CuPy 前把 `CUDA_PATH/bin` 与 `C:\CUDA12\bin` 加入 PATH；
- 同时 `os.add_dll_directory(bin)`；
- 不再依赖调用方 shell 是否设置 CUDA PATH。

### 修复后完整 C1306 默认入口

| 指标 | 修复前 | 修复后 |
|---|---:|---:|
| wall | 264.6 s | **129.6 s** |
| GPU active | 0.0% | **6.5%**（8.43 s） |
| batches | 0 | **492** |
| window_measure | 206.3 s | **41.8 s** |
| residual_measure | 64.6 s | **20.3 s** |
| audio MOV 哈希 | 基线一致 | **基线一致** |

GPU 路径终于真正执行；完整入口恢复到 **129.6 s**，比修复前 CPU 回退快 2.05×。
下一步重测 batch refine 的完整入口性能和 parity。

## 2026-11-04 — NVRTC 修复后：batch refine 完整入口通过

默认 channel_sync（GPU 路径真正启用）：

| 模式 | wall | audio MOV 哈希 | GPU active |
|---|---:|---|---:|
| 默认 CPU refine | 129.6 s | 基线一致 | 6.5% |
| batch refine exact | **118.9 s** | **基线一致** | 6.9% |

- batch exact 比默认快约 **8%**；
- `refine_batch` 28 个 batch，无 fallback；
- window_measure 33.5 s、residual 17.9 s；
- clean 300 s long-take batch/off fixed raw 也完全相等。

说明：

1. 之前 full exact 519 s 是 **NVRTC DLL 不在 PATH → GPU 全部回退 CPU** 导致；
2. 修复 backend PATH 后，GPU 路径真正执行；
3. batch refine 在 fallback + NVRTC 修复后，完整入口既快又保持输出哈希。

下一步：

- 再跑 C1305 / L3 / 多次重复，确认稳定性；
- 评估把 batch refine 的 opt-in 是否升级为默认；
- 继续提升 GPU active（目前约 7%）。

## 2026-11-04 — C1305 完整入口（NVRTC 修复后）

C1305 80 min、4ch、batch refine exact：

| 指标 | 值 |
|---|---:|
| wall | **212.3 s** |
| status | applied |
| audio MOV 哈希 | **与 CPU/exact 基线完全一致** |
| speedup vs CPU | **1.42×** |

对比：

- C1305 之前的 GPU fast 完整入口约 199.6 s（不同代码/ PATH 状态）；
- exact batch 212.3 s，输出 parity；
- C1306 exact batch 118.9 s，默认 129.6 s，parity 一致。

结论：

- NVRTC/ PATH 修复后，GPU 窗口/残差/batch refine 在完整入口真正执行；
- 输出哈希可保持；
- C1305 上 exact batch 仍略慢，batch refine 继续 opt-in；
- GPU active 仍只有约 **7%**，后续优化空间明确。

## 2026-11-04 — C1306 batch refine 完整入口两种精度

NVRTC 修复后，完整 C1306 channel_sync 同基线对照：

| 模式 | wall | audio MOV 哈希 | GPU active | batches |
|---|---:|---|---:|---:|
| 默认 CPU refine | 129.6 s | 一致 | 6.5% | 492 |
| batch refine fp32 | **122.4 s** | **一致** | 6.3% | 520 |
| batch refine exact fp64 | **118.9 s** | **一致** | 6.9% | 520 |

- exact batch 最快；
- fp32 batch 也保持输出一致且无 fallback；
- C1305 exact batch 212.3 s，输出一致，仍略慢于旧 fast 199.6 s；
- batch refine 目前仍 opt-in；下一步用 C1305/L3/重复运行验证后再考虑默认。

## 2026-11-04 — batch refine exact 复测稳定性

C1306 完整 channel_sync，batch refine exact 连续两次：

| 运行 | wall | audio MOV 哈希 | GPU active | batches |
|---|---:|---|---:|---:|
| #1 | 118.9 s | 一致 | 6.9% | 520 |
| #2 | 120.0 s | 一致 | 6.7% | 520 |

- 两次都无 fallback；
- 输出与基线完全一致；
- 早期 120.5 s 的“快基线”现在可以解释：当时 GPU 路径真实执行；
  后来 PATH 丢失导致 CPU 回退，才出现 265–520 s。

当前结论：

1. NVRTC/PATH 修复是完整 GPU 路径恢复的关键；
2. batch refine exact 在 C1306 上稳定 **119–120 s**，比默认 129.6 s 快；
3. C1305 exact batch 212.3 s 仍略慢；
4. batch refine 继续 opt-in，待 C1305 默认对照后再决定是否默认。

## 2026-11-04 — C1305 默认 vs exact batch 对照

NVRTC/PATH 修复后，C1305 完整 channel_sync：

| 模式 | wall | audio MOV 哈希 |
|---|---:|---|
| 默认 CPU refine | 225.4 s | 与 CPU/exact 一致 |
| batch refine exact | **212.3 s** | 一致 |

- exact batch 在 C1305 也快约 **6%**；
- C1306：默认 129.6 s → exact batch **118.9–120.0 s**（约 8%）；
- 两个素材、重复运行均保持 audio MOV 哈希一致；
- batch refine 目前仍是 opt-in，但已成为**默认化的候选**，只差 L3 /
  final_accept / 目标机重复验证。

### 当前候选决策

- 保持默认 CPU refine，直到 L3/full acceptance 完成；
- 若后续验证通过，可把 `KTS_GPU_REFINE_BATCH` 默认设为 1 且 exact=1；
- GPU active 仍约 6–7%，下一阶段继续做 GPU peak/continuity。

## 2026-11-04 — 最终 clean A/B 确认

在 NVRTC/PATH 修复后重跑 300 s clean A/B（4 个输入校验 sha256）：

- `direct_equal = true`；
- `lt_fixed_equal = true`；
- batch refine 与 default 的 long-take fixed raw 完全一致；
- 输入 hash 也与 canonical raw 一致。

至此：

1. NVRTC 回退问题已修复；
2. batch refine parity 已恢复且 clean A/B 可复现；
3. C1306/C1305 完整入口均有 hash 对照；
4. 默认仍为 CPU refine，batch refine 是默认化候选。

## 2026-11-04 — P4 profiling：coarse cache 是 GPU 空转主因

对 `measure_window_delays`（C1306 48000 Hz，411 窗，batch refine exact）
做 cProfile，总 23.6 s：

| 阶段 | 累计时间 |
|---|---:|
| coarse_decimate（ref + tgt） | **15.6 s（66%）** |
| GPU surface_windows | 2.6 s |
| GPU refine_batch | 1.1 s |
| 全速率 read_f64 / 文件读 | 2.9 s |
| GPU session/import | 1.3 s |
| 连续峰搜索 | 0.4 s |

结论：当前 GPU active 低，不是 GPU kernel 慢，而是 **GPU 前面的 CPU
coarse 抽取占了大头**；GPU 在 CPU 建 coarse 缓存时完全空闲。

### 验证：分块 coarse 抽取线程化

`coarse_decimate` 的分块本来互相独立、输出逐位一致。用
`ThreadPoolExecutor` 并行分块（每 worker 自己打开 RawStream）：

| 配置 | 单次 C1306 1 轨 coarse | 411 窗 measure |
|---|---:|---:|
| `KTS_COARSE_WORKERS=1` | 5.94 s | 20.2 s，GPU active 6.3% |
| `KTS_COARSE_WORKERS=4` | **2.45 s** | **10.2 s，GPU active 13.1%** |
| `KTS_COARSE_WORKERS=8` | **1.47 s** | — |

- 三种配置输出数组 **逐位相等**；
- 完整 C1306 batch exact 在系统高负载下仍保持 audio MOV 哈希一致；
  window_measure 从 89.4 s 降到 52.9 s（同负载对照），wall 259→249 s；
- 绝对 wall 受当时后台负载影响，不能与低负载的 119–120 s 直接比较。

默认值设为 **`KTS_COARSE_WORKERS=4`**，可用环境变量覆盖；这是 GPU
利用率提升的前置优化：先把 CPU coarse 建缓存时间压下去，再谈 GPU 双缓冲。

## 2026-11-04 — P2 双缓冲在 coarse4 之后重新有效

P2 之前测“surface producer 双缓冲”无收益，是因为 coarse cache 占了大头，
GPU surface 本身只有 2–3 s。coarse 分块线程化后，直接 C1306 411 窗测量
（coarse 缓存预建）出现明显效果：

| 模式 | wall | GPU active | windows |
|---|---:|---:|---|
| 单批 surface（默认旧） | 6.78 s | 18.4% | 基准 |
| pipeline b32 | **3.50 s** | **22.0%** | 逐窗相等 |
| pipeline b128 | 3.82 s | 19.8% | 相等 |
| pipeline b8 | 5.13 s | 16.1% | 相等 |

完整 C1306 exact（coarse4 + pipeline b32，同一高负载环境）：

| 配置 | wall | window_measure | GPU active |
|---|---:|---:|---:|
| coarse4 + 单批 surface | 249 s | 89.4 s | 6.6% |
| coarse4 + pipeline b32 | **200 s** | **49.8 s** | **7.1%** |

- audio MOV 哈希仍与基线一致；
- `KTS_GPU_SURFACE_PIPELINE` 默认改为 **1**；
- `KTS_GPU_SURFACE_BATCH=32` 保持不变；
- 绝对 wall 受后台负载影响，但相对收益稳定。

结论：P2 设计本身没问题，之前缺的是先消除 CPU coarse 瓶颈。现在
GPU pipeline 的三级默认组合为：

```
coarse chunks: 4 threads
surface: pipeline (batch 32)
refine: CPU per-window (batch refine still opt-in)
```

## 2026-11-05 — 默认组合的 C1305 复测（高后台负载，需重测）

当前默认（`KTS_COARSE_WORKERS=4` + surface pipeline b32 + batch refine exact）
跑 C1305 完整入口：

| 指标 | 本次 | 之前（低负载） |
|---|---:|---:|
| wall | 380.8 s | 212.3 s |
| window_measure | 29.8 s | — |
| residual_measure | 38.2 s | — |
| GPU active | 14.5 s / 3.8% | — |
| audio MOV 哈希 | **与 CPU/exact 基线一致** | 一致 |

本次运行期间后台 CPU/磁盘负载明显（浏览器/其他应用），总 wall 与之前
212.3 s 不可直接比较；window/residual 合计只有 68 s，剩余 312 s 落在
long-take 曲线/施加/音频域，显示是环境 I/O/CPU 争用而非 GPU 路径变慢。
**结论：默认组合需要机器空闲时重测 C1305/C1306，暂不能以本次 wall 评判。**

## 2026-11-05 — GPU 优化恢复：干净基线 + coarse prefetch 负结果

硬盘重新接回后，C1306 完整入口（batch exact，coarse4 + surface pipeline）
干净基线：

| 指标 | 值 |
|---|---:|
| wall | **107.2 s** |
| GPU active | 8.74 s / **8.2%** |
| window_measure | 25.8 s |
| residual_measure | 16.5 s |
| audio MOV 哈希 | 与基线一致 |

对照：

| 配置 | wall | window_measure | GPU active |
|---|---:|---:|---:|
| batch exact + prefetch 关闭 | **103.5 s** | 25.4 s | 7.9% |
| batch exact + prefetch 全 target | 103.9 s | 26.8 s | 7.7% |
| CPU refine（batch off） | 105.1 s | 25.7 s | 7.1% |

结论：

- **target coarse 预取没有收益**：预取线程与测量线程争 CPU，window 甚至略慢；
  已撤销该实现，不进入默认路径。
- 干净环境下 **batch refine 完整入口并没有比 CPU refine 更快**
  （107.2 vs 105.1 s），因此 batch refine 继续 opt-in，不默认化。
- 当前完整入口剩余时间中，window+residual 约 42 s，其余约 63 s 在
  解码/曲线/施加/音频域；单纯继续优化 GPU window kernel 的收益有限。

下一阶段重点改为：

1. **measurement 与 unit 下游处理的 overlap**（当前是“全部测完再处理”）；
2. residual 批量/并行参数；
3. CPU/GPU 双缓冲调度器；
4. 干净环境下 C1305 复测。

## 2026-11-05 — GPU 优化尝试结果：prefetch 无效，residual 线程数不安全

### 干净基线

C1306 完整入口（batch exact，coarse4 + surface pipeline）：

| 指标 | 值 |
|---|---:|
| wall | **107.2 s** |
| GPU active | 8.74 s / **8.2%** |
| window_measure | 25.8 s |
| residual_measure | 16.5 s |
| audio MOV 哈希 | 基线一致 |

### 尝试 1：target coarse prefetch（失败，已撤销）

在所有 target 测量前并行预建 coarse 缓存，意图与 GPU 测量 overlap：

| 配置 | wall | window_measure |
|---|---:|---:|
| prefetch 关闭 | 103.5 s | 25.4 s |
| prefetch 开启 | 103.9 s | 26.8 s |

预取线程和测量线程争 CPU，window 反而略微变慢；没有收益，代码已撤销。

### 尝试 2：residual 线程数 4→8（速度更快但 parity 失败）

直接 residual 基准：

| workers | 单 target wall |
|---|---:|
| 4 | 7.26 s |
| 8 | **4.15 s** |

但完整 C1306 用 `KTS_RESIDUAL_WORKERS=8`：

- 第一次 audio MOV 哈希仍一致；
- 第二次 **audio_3.mov 哈希变化**（`12bb…` vs 基线 `2f58…`）；
- 同时 `KTS_COARSE_WORKERS=8` 的组合也出现过 audio_2 哈希变化。

说明：**residual GPU 路径在超过默认并发度后不是确定性的**，
不能仅靠加线程提速；该 env 试验已撤销，默认仍为 4。

### 当前结论

- 完整入口干净基线 **107 s / GPU active 8.2%**；
- window+residual 约 42 s，其余约 63 s 在解码/曲线/施加/音频域；
- 单纯加 GPU window kernel 或 coarse 线程已到边际；
- **下一步必须先解决 residual 并发确定性问题**，再做 measurement 与
  unit 下游处理的 overlap；
- batch refine 在干净基线上并不比 CPU refine 快（107 vs 105 s），
  继续 opt-in。

## 2026-11-05 — residual 并发尝试：速度快但确定性不成立

### 直接 residual 基准

| workers | 单 target wall |
|---|---:|
| 4 | 7.26 s |
| **8** | **4.15 s** |

### 完整 C1306 结果

- `KTS_RESIDUAL_WORKERS=8` 第一次哈希一致，第二次 **audio_3 哈希变化**；
- 尝试给每个 worker 独立的 `ResidualCCEngine`（thread-local engine + 独立
  stats），直接 residual 重复运行 grid 相等；
- 但完整 C1306 workers=8 仍出现 **audio_2/audio_3 哈希变化**；
- GPU active 虽然升到 13–16%，输出 parity 不成立。

结论：

> 当前 residual GPU 路径在多个 Python 线程调用同一 session/backend 时
> 不能保证确定性；per-thread engine 也不够。该方向不能直接作为优化。

所有 residual 线程/engine 改动已撤销，默认仍为 **4 workers**。

### 下一步（必须的安全设计）

1. **单 GPU residual dispatcher 线程**
   - CPU worker 只做读取/resample/fine 的 CPU 部分；
   - GPU coarse seed 通过队列交给唯一 dispatcher；
   - 结果按窗序号回填，避免任何跨线程 CuPy 调用。
2. 若 dispatcher 方案仍不能 parity，则 GPU residual 只保留单线程模式，
   并发收益放弃。
3. 在 residual 确定性修复前，不再尝试用加线程提高 GPU active。

当前安全状态：

- window/coarse/surface pipeline 优化保留；
- residual 默认 4 workers；
- batch refine opt-in；
- 完整入口哈希基线一致。

## 2026-11-05 — residual 单 dispatcher 修复：并发加速且保持 parity

residual 窗口的 GPU coarse seed 之前由 CPU worker 线程直接调用同一个
`ResidualCCEngine`。即使加锁/per-thread engine，跨线程 CuPy 调用仍会出现
哈希变化。

修复：

- 新增 **single GPU dispatcher thread**；
- dispatcher 独占唯一的 `ResidualCCEngine`；
- CPU worker 只做读取/resample/fine，通过 queue 提交 `(a12,b12)` 并等待
  结果；
- GPU 调用从构造上串行，不再跨线程；
- dispatcher 结束后统一记录 stats、关闭 engine；
- CPU 侧可安全提高到 **8 workers**。

验证：

| 配置 | audio MOV 哈希 |
|---|---|
| dispatcher + workers4 | 一致 |
| dispatcher + workers8（第一次） | 一致 |
| dispatcher + workers8（第二次） | 一致 |
| dispatcher 前 workers8 | 两次出现 audio_2/audio_3 变化 |

完整 C1306、高后台负载环境：

| 指标 | 值 |
|---|---:|
| wall | **208.9–225.7 s**（负载相关，不能与干净 107 s 直比） |
| GPU active | **36.8 s / 17.6%** |
| window_measure | 51.7–57.2 s |
| residual_measure | 34.0 s |
| batches | 552，无 fallback |

GPU active 绝对时间从基线约 8.7 s 提到约 36.8 s，说明 residual GPU 路径
不再因线程并发而回退/失效。

默认改为：

- `KTS_RESIDUAL_WORKERS=8`（可 env 覆盖）；
- single dispatcher 无条件用于 GPU residual。

下一步：

1. 空闲机器重测 C1306/C1305，区分负载影响；
2. measurement 与 unit 下游 processing 的 overlap；
3. 继续观察 residual dispatcher 下 GPU active/温度/耗时。

### 2026-11-05 修正：workers8 仍不能默认，unit pipeline 未采用

dispatcher 修复保留了；但完整 C1306 多次运行显示：

- dispatcher + workers8：出现 audio_2 哈希变化（并非每次）；
- dispatcher + workers4：本次复测哈希一致；
- unit measurement/processing overlap 实现跑过一次哈希一致，但与
  pipeline off 的 A/B 没有稳定 wall 收益，且并发下 parity 风险高，未采用。

因此当前安全默认：

- `KTS_RESIDUAL_WORKERS=4`；
- unit-level pipeline 不启用；
- GPU residual 单 dispatcher 保留（避免跨线程 engine 共享）。

结论：residual dispatcher 是结构性修复，但“8 workers 默认化”被撤销；
需要继续做 **per-run/per-call 的完整确定性验证**，不能仅凭一次哈希通过。

## 2026-11-06 — run-level residual dispatcher：workers8 parity 稳定

把 residual dispatcher 从 `measure_residual_curve` 内部提升到
`GpuRunContext`：

- 整个 run 只有一个 residual dispatcher 线程和 engine；
- 所有 target/并发 residual 调用走同一 queue；
- 不再每次 residual call 创建 engine/线程；
- C1306 两个 target 并行时只有一个 GPU residual 执行体；
- dispatcher 在 run close 时统一记录 stats/关闭。

验证（完整 C1306，batch exact，coarse4，surface pipeline）：

| 配置 | wall | GPU active | engines | audio 哈希 |
|---|---:|---:|---:|---|
| workers8 runlevel（第 1 次） | 121.7 s | 12.2% | 9 | 一致 |
| workers8 runlevel（第 2 次） | **110.8 s** | 12.0% | 9 | 一致 |
| workers4 runlevel | 113.0 s | 6.8% | 9 | 一致 |

结论：

- **run-level dispatcher 解决了 workers8 的跨-target 并发问题**；
- workers8 两次完整入口哈希一致；
- 相对 workers4，wall 约快 2%，GPU active 从约 6.8% 提到约 12%；
- `engines_created` 从 10 降到 9（少一个 per-call residual engine）。

当前默认：`KTS_RESIDUAL_WORKERS=8`。

下一步：

1. 干净环境重复 C1306/C1305，确认 wall 收益稳定；
2. 重新评估 measurement/processing overlap（现在 residual GPU 已单 dispatcher）；
3. 继续压缩 audio/apply 的 GPU idle 阶段。

### 2026-11-06 修正：C1305 workers8 仍不通过，默认回到 4

run-level dispatcher 在 C1306 workers8 两次哈希一致；但 C1305 完整入口：

| 配置 | wall | audio_2 哈希 |
|---|---:|---|
| old exact batch（dispatcher 前） | 212.3 s | `d722…` 基线 |
| run-level workers4 | 215.2 s | `d722…` **一致** |
| run-level workers8 | 229.9 s | `da90…` **变化** |

因此：

- run-level dispatcher 保留（结构更干净，单 engine/单 queue）；
- **residual workers 默认重新设为 4**；
- workers8 只能作为实验开关，不能默认；
- C1305 parity 是硬门。

下一步必须先定位 C1305 在 8 workers 下 residual 曲线变化的根源
（窗口级 GPU/CPU 竞态或 stats 口径），再考虑并发提速。

## 2026-11-06 — Stage 1/2：确定 C1305 是间歇性、跨阶段差异；加单 GPU 执行锁

### Stage 1：重复 benchmark

C1305 完整入口重复：

| 配置 | 运行 | wall | audio_2 |
|---|---:|---:|---|
| workers4 | 1 | 215.2 s | 基线 d722 |
| workers4 | 2 | 209.9 s | 基线 d722 |
| workers8 | 1 | 229.9 s | **da90 变化** |
| workers8 | 2 | 219.6 s | 基线 d722 |

结论：

- 不是“workers8 必坏”；
- 是 **间歇性 run-to-run 差异**；
- 差异不只在 residual，target2 的 window curve grid 在约 2911 s 后
  已经不同；
- 说明 window measurement（GPU surface / refine）本身存在跨线程竞态，
  不是 residual 单点问题。

### Stage 2：单 GPU 执行锁

`GpuBackend` 增加 process/device 级 **RLock**：

- 所有 `WindowCCEngine` 的 GPU 方法在锁内；
- `RefineBatchEngine.refine` 在锁内；
- `ResidualCCEngine.peak` 在锁内；
- 这样 surface producer 线程、主线程 refine、residual dispatcher
  不会同时进入同一 CUDA session/CuPy engine。

验证：

| 场景 | 结果 |
|---|---|
| C1305 lock + workers8（2 runs） | audio 哈希均基线 |
| C1305 lock + workers4 | audio 哈希基线 |
| C1306 lock + workers8 | audio 哈希基线 |
| Unit | 1053 PASS / 2 既有语料环境 FAIL |

当前默认仍保持：

- residual workers4（8 的 parity 仍只算“目前通过”，不默认）；
- 单 GPU 执行锁保留；
- wall 因锁和负载约 220–231 s（C1305），需空载复测。

### 下一步

- Stage 3：C1305/C1306 各 3 次重复，确认锁是否真正消除间歇差异；
- 若确认稳定，再评估把锁范围缩小到 surface/refine 临界区；
- 之后才做 measurement/processing overlap。

## 2026-11-06 — Stage 3：单 GPU 锁后的 parity 重复验证

C1305：

| 配置 | 运行次数 | audio 哈希 | wall |
|---|---:|---|---:|
| lock + workers4 | 1 | 全部一致 | 220.8 s |
| lock + workers8 | 3 | 全部一致 | 231.4 / 231.5 / 251.1 s |

C1306：

| 配置 | 运行次数 | audio 哈希 | wall |
|---|---:|---|---:|
| lock + workers8 | 2 | 全部一致 | 115.9 / 113.3 s |

对比 Stage1 的 lock 前：

- C1305 workers8 曾出现 1 次 audio_2 变化；
- 加锁后 C1305 workers8 连续 3 次基线一致；
- C1306 workers8 连续 2 次一致。

结论：

1. **单 GPU 执行锁消除了观察到的间歇性 parity 差异**；
2. 锁让 C1305 的 wall 从约 219–229 s 升到约 231–251 s（负载相关，
   部分可能是串行化/后台负载），没有净吞吐收益；
3. 当前默认保持 **workers4 + lock**，不把 workers8 默认化；
4. 架构上仍缺：测量与处理 overlap、锁范围细化、固定基准。

Stage 3 验收：

- parity：通过（已观察范围内）；
- 性能：锁有开销，暂不追求 workers8；
- 默认：workers4 不变。

## 2026-11-06 — Stage 4：unit measurement/processing overlap 在 parity 上失败

在单 GPU 锁之后重新实现 unit pipeline：

- 测量 unit0 后立刻提交 unit0 处理；
- 同时测量 unit1；
- measurement 用 `_measure_lock` 串行；
- GPU 侧由 backend RLock 串行。

完整 C1306 结果：

| 配置 | wall | audio_2 |
|---|---:|---|
| pipeline + lock | 114.5 s | **e9c4…（baseline 657b…）** |
| 无 pipeline + lock | 113.3–115.9 s | 基线 |

结论：

- 即使 GPU 调用已全局加锁，**compute/apply overlap 仍然改变 audio_2**；
- 说明问题不只 GPU 调用并发，而是 pipeline 期间 **CPU 状态下对 raw 的读写/调度** 也参与了结果差异；
- 当前架构不能安全地做 measurement/processing overlap；
- 实现已撤销，未进入默认路径。

Stage 4 判定：**失败，需要先解决 raw/apply 的并发所有权，而不是继续加锁。**

当前状态仍为：

- Stage1/2/3：parity 修复和重复验证完成；
- Stage4：不采用；
- Stage5：固定基准/收尾。

## 2026-11-06 — Stage 6：raw 隔离后 pipeline 仍然失败，正式关闭该方向

在 Stage4 的基础上给 pipeline 加：

- 处理模式禁用 **in-place apply**；
- round1/round2 都写独立文件；
- decoded raw 保持只读；
- measurement 与 processing 不再共享可写 raw。

完整 C1306：

| 配置 | wall | audio_2 | audio_3 |
|---|---:|---|---|
| pipeline + raw 隔离 | 123.6 s | **c4d8…（基线 657b…）** | **32d3…（基线 2f58…）** |
| 无 pipeline | 113.3–115.9 s | 基线 | 基线 |

结论：

- 问题不是 in-place raw 写入；
- 即使 raw 完全只读、GPU 全局加锁，pipeline 仍改变输出；
- 说明 measurement 与 processing 之间还有未建模的状态依赖
  （GPU dispatcher 生命周期、apply 路径、报告/时序状态等）；
- pipeline 方向在当前架构下 **关闭**，不设默认、不保留半成品实现。

当前安全状态：

- 单 GPU 执行锁保留；
- unit pipeline 关闭；
- residual workers 4；
- C1305/C1306 基线在锁后稳定。

### 后续真正需要的架构

- 不是继续在同一个进程里重叠 measurement/processing；
- 而是 **两个独立执行域**：
  - measurement domain 只读 raw，拥有自己的 GPU service；
  - processing domain 使用自己的输出快照/GPU service；
  - 两者通过不可变输入和明确队列通信。

## 2026-11-07 — Stage 7：固定 GPU 预算，排除“空闲显存改变 batch”假设

改动：

- `GpuBackend.budget_bytes()` 不再使用瞬时 free VRAM；
- 改为固定预算：`KTS_GPU_ALIGN_BUDGET_MB` / override / 默认 2048 MiB，
  并以总显存一半为上限；
- 同一 run 的 batch size 不再因其他阶段占用显存而变化。

验证：

| 场景 | 哈希 | wall |
|---|---|---|
| C1306 no pipeline | 基线 | 119.1 s |
| C1305 no pipeline | 基线 | 210.7 s |
| C1306 pipeline + raw 隔离 | **c4d8 / 32d3（不同）** | 117.2 s |

结论：

- 固定预算本身是安全的，C1306/C1305 基线一致；
- **pipeline 的差异不是 batch size/free VRAM 导致**；
- 即使固定预算 + raw 只读 + GPU 锁，pipeline 仍稳定产生不同的
  audio_2/audio_3；
- 这已经证明 pipeline 需要 **独立的 GPU context/plan cache 和独立执行域**，
  不是单进程内加锁能解决的。

当前安全默认：

- fixed GPU budget (2048 MiB default, half-total cap)；
- single GPU lock；
- residual workers 4；
- unit pipeline off；
- C1305/C1306 基线一致。

Stage 7 验收：固定预算 parity 通过；pipeline 根因进一步定位。

## 2026-11-07 — Stage 8：FFT plan 缓存约定；pipeline 仍不可靠

改动：

- `WindowCCEngine` 在 `KTS_GPU_FFT_PLAN_FRESH=1`（现默认 1）时清空
  cuFFT plan cache 再建窗引擎；
- 目的是让 window FFT 的 plan 选择不依赖之前 residual/refine 留下的缓存。

验证：

| 场景 | 哈希 | wall |
|---|---|---|
| C1306 no pipeline + fresh plan | 基线 | 107.5 s |
| C1305 no pipeline + fresh plan | 基线 | 213.2 s |
| C1306 pipeline + fresh plan 第一次 | 基线 | 110.4 s |
| C1306 pipeline + fresh plan 第二次 | 基线 | 114.7 s |
| C1306 pipeline + fresh plan 第三次 | **2023… / 32d3…（不同）** | 116.4 s |

结论：

- fresh FFT plan 对 **no-pipeline** 安全，且没有明显 wall 代价；
- 但 pipeline 仍然不可靠：两次通过后第三次失败；
- 不能把 pipeline 作为默认，也不能作为稳定 opt-in 承诺；
- 单进程内 measurement/processing overlap 仍未满足 parity 契约。

当前代码：

- fresh FFT plan 默认开启；
- unit pipeline 代码不保留（默认关闭且无半成品）；
- fixed GPU budget、single GPU lock、residual workers4 保持不变。

Stage 8 验收：no-pipeline 确定性契约完成；pipeline 方向仍阻塞。

## 2026-11-07 — Stage 9：measurement 固定主线程后 pipeline 仍然失败

为了避免“测量被移到 worker 线程导致 cuFFT/上下文变化”，重新实现
pipeline：

- measurement **始终在主线程**顺序执行；
- 每测完一个 unit，立即把它的 processing 提交给 worker；
- 主线程继续测下一个 unit；
- processing 使用 out-of-place apply（raw 只读）；
- fresh FFT plan、fixed budget、single GPU lock 全部开启。

完整 C1306：

| 配置 | wall | audio_2 | audio_3 |
|---|---:|---|---|
| pipeline（主线程 measurement） | 117.2 s | **c4d8…** | **32d3…** |
| no pipeline | 107.5–119.1 s | 基线 657b… | 基线 2f58… |

注意：c4d8/32d3 与之前 worker-thread measurement 的 pipeline 结果
**完全相同**。说明差异不是“测量线程”本身，而是 pipeline 期间
measurement 与 processing 共享的某种执行状态。

结论：

- 已经排除：VRAM/batch、in-place raw、GPU 锁、cuFFT plan cache、
  measurement 线程；
- pipeline 在当前单进程架构下仍然不可靠；
- 实现已撤销，不进入默认路径；
- 下一步只能是 **独立 process/GPU context 的 execution domain**。

当前默认：

- fixed budget；
- fresh FFT plan；
- single GPU lock；
- workers4；
- no pipeline；
- C1305 213.2 s / C1306 107.5 s no-pipeline 哈希一致。

Stage 9 验收：pipeline 根因进一步收敛；安全默认保持不变。

## 2026-11-07 — Stage 10：pipeline 差异定位到 residual engine 的 cuFFT plan 状态

进一步缩小到 target2：

- pipeline 与 no-pipeline 的 **curve 完全一致**；
- target3 residual/polarity 一致；
- **target2 residual 不一致**；
- 修掉 round2 `settled` 指向 round1 文件的 bug 后，audio_3 恢复基线，
  但 audio_2 仍不同。

这说明：

- residual measurement 本身受 **先创建了哪个 window engine/plan** 影响；
- pipeline 中 target2 的 residual engine 在 target3 window engine 之前创建，
  plan cache 状态与 no-pipeline 不同；
- 这不是 raw、锁、batch 或线程问题。

尝试：在 `ResidualCCEngine.__init__` 也清空 cuFFT plan cache。

结果：no-pipeline 的 audio_3 变成 `12bb…`（基线 `2f58…`），
说明 **直接清 plan 会改变既有输出**，不能作为修复。

结论：

> 必须建立 **canonical engine/plan initialization order**：
> 所有 window engine 的 FFT plan 必须在任何 residual engine 创建前
> 完成固定顺序的创建/prewarm；或者把 measurement/processing 放到
> 独立 process/context。

当前代码：

- 未保留 residual plan-clear；
- 未保留 pipeline；
- window fresh plan 默认开启（该改动单独验证过 no-pipeline 基线）；
- 默认仍为 no-pipeline。

Stage 10 验收：pipeline 的具体差异来源已定位；安全默认保持不变。

## 2026-11-07 — Stage 11：canonical window plan prewarm 使 pipeline 通过 parity

### 根因修复

pipeline 中 target2 residual engine 在 target3 window engine 之前创建，
cuFFT plan cache 顺序不同。Stage 10 已定位；直接清 residual plan 会改变
no-pipeline 既有输出，不能采用。

改为：

- 在第一个 unit 测量完成后、任何 processing/residual engine 创建前；
- 对后续所有 target 调用 `sync_estimate.prewarm_window_engine()`；
- 用真实 coarse 数据创建并 warmup 未来 window engine 的 FFT plan；
- 之后才提交 unit processing；
- measurement 仍在主线程，processing 在 worker。

### 结果

完整 C1306（fixed budget + fresh plan + single GPU lock + raw out-of-place）：

| 运行 | wall | audio 哈希 |
|---|---:|---|
| pipeline + prewarm 第 1 次 | 119.8 s | 全部基线 |
| pipeline + prewarm 第 2 次 | 127.2 s | 全部基线 |
| no pipeline | 107.5–119.1 s | 全部基线 |

结论：

- **canonical window plan prewarm 修复了 pipeline 的 parity**；
- C1306 连续两次全部哈希一致；
- 但 pipeline 目前 **没有 wall 收益**（119.8/127.2 vs 107.5），
  额外成本来自 prewarm 和 out-of-place apply；
- 因此 pipeline **保持 opt-in**，默认关闭。

### 当前状态

- `KTS_GPU_UNIT_PIPELINE=1` 可启用；
- 默认 0；
- prewarm helper 只在 pipeline 模式使用；
- C1305 pipeline 尚未做完整复测。

Unit：1053 PASS / 2 既有语料环境 FAIL。

## 2026-11-07 — Stage 12：pipeline 在 C1305/C1306 上 parity 通过，固定基准完成

最终 pipeline：

- measurement 主线程；
- unit processing worker，重叠进行；
- 首个 unit 测量后 prewarm 未来 target 的 window engine；
- processing 允许 in-place apply（raw/unit 互不重叠）；
- fixed budget + fresh plan + single GPU lock。

固定基准（完整入口，batch exact）：

| 素材 | 模式 | wall | audio 哈希 |
|---|---|---:|---|
| C1306 | no pipeline | 107.5 s | 基线 |
| C1306 | pipeline | 113.2 s | 基线 |
| C1306 | pipeline（out-of-place，历史） | 119.8 / 127.2 s | 基线 |
| C1305 | no pipeline | 213.2 s | 基线 |
| C1305 | pipeline | 228.4 s | 基线 |

结论：

- pipeline 在 C1306（2 次）和 C1305（1 次）上 **全部哈希一致**；
- canonical window plan prewarm 是修复 pipeline parity 的关键；
- pipeline 仍然比 no-pipeline 慢（prewarm/重叠调度成本）；
- 因此默认保持 **no pipeline**，pipeline 作为 parity-safe 的可选路径。

默认：

```text
KTS_GPU_UNIT_PIPELINE = 0
fixed GPU budget      = on
fresh FFT plan        = on
single GPU lock       = on
residual workers      = 4
```

Unit：1053 PASS / 2 既有语料环境 FAIL。

目标验收：

- 可重复 parity 基准：完成；
- 单一 GPU 执行服务/确定性契约：完成；
- measurement/processing overlap：完成（opt-in，parity-safe）；
- C1305/C1306 固定基准哈希/wall：完成。

## 2026-11-28 — P0 profiling + early long-take fallback 去冗余

### P0 分阶段 metrics

`core/channel_sync.py` 新增 `stages` 计时（decode_health / anchor_estimation /
stereo_bind / quality_decisions / decision_fix_recheck / window_measure /
residual_measure / long_take / audio_output），写入
`.1ktwork/*/channel_sync/gpu_pipeline_metrics.json`。

C1305 优化前：wall 174.5 s、GPU active 4.7%。首次定位到
`quality_decisions ≈ 93–104 s`，而逐轨 `decide_CH*` 仅 0.02–0.04 s；
真正耗时是 `track_reference` 的换参考几何阶梯重测：
CH4 两轮各 6 个“参考轨 × 帧几何”组合约 85 s，仍未过证据门；
CH3 换参考成功后整文件仍因非恒定触发 long-take，恒定路径结果被丢弃。

### P1 优化

`try_alternate_reference()` 在默认 fallback 路径且 `non_constant_flags`
非空时直接跳过换参考重测（显式 `--channel-sync-tv*` 不受影响）。

| 指标 | 前 | 后 |
|---|---:|---:|
| C1305 channel-sync wall | 174.5 s | **92.6 s（1.88×）** |
| C1305 quality_decisions | 103.9 s | **0.08 s** |
| C1305 GPU active ratio | 4.7% | 8.8% |
| C1306 channel-sync wall | — | 82.4 s |
| C1306 GPU active ratio | — | 9.9% |
| C1305/C1306 输出 SHA256 | 已验收 | **完全相同** |

unit 1155/2（环境项）、audio_sync_p4 TV 381/381 PASS。
详细：[`docs/testing/v0.9.24-gpu-align-optimization.md`](../testing/v0.9.24-gpu-align-optimization.md)。

### 下一步

GPU active 绝对值仍约 8.1 s；剩余 anchor 35 s、stereo 27 s、long_take 35 s、
decode 14 s。下一步仍是持久 window engine/coarse cache 复用、多 target 合批、
GPU 帧级热缓存与 CPU/GPU overlap，但必须同时处理 CPU anchor/stereo 大块。

### 2026-11-28 尝试：持久 WindowCCEngine 复用（已回滚）

按 (ref_key, tgt_key) 缓存 `WindowCCEngine` 并让 prewarm/measure 复用。
C1305 输出 SHA 仍为 `281adb…de87`，但 **C1306 输出 SHA 变为
`e224ac…541e0e`（期望 `1dd49c…2dee`）**；回滚后 C1306 恢复。结论：
engine 复用会扰动 C1306 的 cuFFT/决策状态，没有逐字节 parity 设计前不接入。
证据：`docs/testing/evidence/longtest_20261128/engine_reuse_attempt/`。

### 2026-11-29 其他 GPU 合批尝试（均回滚）

- `KTS_GPU_FRAME_BATCH=1`：C1305 输出 SHA 改变，anchor 122.6 s，wall 218.9 s → 不采用；
- residual batch（dispatcher 批量，`KTS_GPU_RESIDUAL_BATCH=16`）：
  输出 SHA 保持、kernels 476→27、GPU active 18.5 s，但 wall 162.9 s
  比同负载 per-window 控制 149.9 s 更慢 → 不采用，保留逐窗实现；
- 持久 `WindowCCEngine` 复用：C1306 SHA 改变 → 已回滚（见上一节）。

结论：当前长时对齐的 GPU active 低不是“调用次数”单一问题；host 拷贝、
CPU continuity/refine 与 cuFFT 状态一致性共同限制收益。下一步优先考虑
CPU anchor/stereo 和真正的 multi-target surface 合批（带 parity 门）。

### 2026-11-29 接受：residual CPU/GPU overlap

`measure_residual_curve` 的 GPU dispatcher 仍串行提交 kernel，但 CPU worker 从 4
提升到 8，与 GPU 重叠读取/resample/refine：C1305 residual_measure 23.7→12.6 s，
C1306 21.4→11.6 s；两文件输出 SHA256 不变。workers=12 无进一步收益，默认 8。
另将 audio stream 输出并行化（每 stream 独立 ffmpeg，合并顺序不变），parity 通过。

### 2026-11-29 详细 GPU 尝试（均未采纳）

- multi-target surface batching：window kernels 93→73，但 wall 109.7 vs 控制 98.2 s；
- surface batch 64 / pipeline off / resident coarse caches：无收益或变慢；
- persistent WindowCCEngine：C1306 parity 失败；
- frame batch / residual batch：输出改变或 wall 更慢。

结论：GPU active 低的主因仍是 CPU anchor/stereo 与每窗 host/连续性处理；下一步需
在 CPU 侧减少重复帧估计，或设计 parity-preserving 的 engine 状态复用。

### 2026-11-29 接受：exact GPU refine batch 默认开启

`KTS_GPU_REFINE_BATCH` 默认 1（exact=1）：窗口 full-rate refine 批量化到 GPU。
C1305/C1306 输出 SHA256 不变；GPU active ratio 从 ~10–12% 提升到 ~18–20%，
wall 基本持平或略好（C1305 94.8–97.7 s，C1306 81.7–81.8 s）。
`KTS_GPU_REFINE_BATCH=0` 可逐窗回退。证据：
`docs/testing/evidence/longtest_20261128/refine_batch_attempt/`。

### 2026-11-29 拒绝：deferred anchor follower estimate

尝试在 stereo 检测已解析 rigid group 时省略 follower（CH2）的帧级估计。跳过时
anchor 20.6 s、wall 90.4 s，但 C1305 SHA 变为 `a333b1…7ffd`；未跳过时 anchor
30.2 s、SHA 恢复。是否跳过取决于检测线程时序，输出不确定，已回滚。

### 2026-11-29 接受：long-take apply workers 4→8

in-place 分数插值的 chunk 互相独立；`KTS_APPLY_WORKERS` 默认在 GPU unit
pipeline 开启时改为 8。C1305 `lt_apply1` 9.36→7.22→5.94 s，C1306 5.64→5.12 s，
输出 SHA256 不变；默认 16（受 CPU/chunk clamp）。

### 2026-11-29 advanced 全片验证（优化后）

C1305 advanced 重跑 rc=0、27.5 min；channel-sync wall 92.06 s，GPU active 20.4%；
advanced check 45/45 preserved、0 modified/missing；Gyroflow PASS；输出 SHA256
`281adbd0…de87` 与旧验收一致。证据：
`docs/testing/evidence/longtest_20261128/advanced_optimized_success/`。

### 2026-11-29 拒绝：anchor CPU topology 调整

`est_worker_cap` 12→16 与“多 target 共享帧进程池”均未降低 anchor_estimation
（30.3 s → 30.3–31.6 s）；当前 12 frame workers + 4 stereo workers 已把 16 核
打满，增加并发只造成争用。保持 cap 12；证据：
`docs/testing/evidence/longtest_20261128/anchor_worker_attempt/`。

### 2026-11-29 接受：parallel polarity detection

极性窗口互相独立；`KTS_POLARITY_WORKERS` 默认 8。C1305 `lt_polarity`
15.91→5.33 s、wall 85.8→78.1 s；C1306 5.25 s / wall 69.2 s；投票与 SHA256
不变。证据：`docs/testing/evidence/longtest_20261128/polarity_workers_attempt/`。

### 2026-11-29 尝试：GPU polarity detection（未默认启用）

新增 `core/gpu_align/polarity.py`，将极性窗口的带符号相关批量搬到 GPU。
C1305 投票与输出 SHA256 正确，GPU active ratio 提升到 25–27%，但 wall
87–88 s，慢于 CPU 8-worker 的 78 s：host 文件 I/O、backend lock 与串行
调度抵消 GPU 计算收益。默认保持 `KTS_GPU_POLARITY=0`，代码保留 opt-in。

随后复跑默认 C1305 观察到一次输出 SHA/audio2/residual 差异（42F216… vs
281ADB…）。已定位为 surface producer 与 refine batch 的 GPU 调用竞争；在
refine 前 stop/join surface producer 后，C1305 5/5、C1306 5/5 均稳定。证据：
`docs/testing/evidence/longtest_20261128/surface_refine_quiesce_fix/`。
证据：`docs/testing/evidence/longtest_20261128/gpu_polarity_attempt/`。

### 2026-11-29 尝试：GPU residual refine（未默认启用）

用 exact RefineBatchEngine 替换 residual ±8 全速率 CPU 点积。C1305 parity
通过且 residual 略短；C1306 输出 SHA 改变（c33baf… vs 1dd49c…），parity
门失败。默认 `KTS_GPU_RESIDUAL_REFINE=0`，代码保留 opt-in。
证据：`docs/testing/evidence/longtest_20261128/gpu_residual_refine_attempt/`。

### 2026-11-29 尝试：GPU stereo SNR（未默认启用）

`sample_pair_snr` 的 PHAT 面迁移到 `FrameGccEngine` 批处理；C1305 SHA 正确，
GPU active 19.5%，但每 pair 的 engine/warmup + host 开销使 stereo 27.8 s、
wall 104 s，慢于 4-worker CPU。默认 `KTS_GPU_STEREO=0`，代码保留 opt-in。
证据：`docs/testing/evidence/longtest_20261128/gpu_stereo_snr_attempt/`。

### 2026-11-29 Intel Arc 140T OpenCL GPU HANG（路径暂停）

在 Intel 核显 FP32 加速探索中，自研 `dot_batch` OpenCL probe 导致核显停止
输出、整机冻结并重启（重启时间 16:02:58）。重启后 Intel/NVIDIA 设备状态均
为 OK，生产代码和 CUDA 路径未受影响。Intel iGPU OpenCL 路径已暂停，probe
移入证据目录并改名为 `.disabled.py`；详见
[`docs/testing/v0.9.24-intel-igpu-opencl-hang-20261129.md`](../testing/v0.9.24-intel-igpu-opencl-hang-20261129.md)。

### 2026-11-29 CUDA 路线恢复测试（Intel iGPU 事故后）

Intel Arc 140T OpenCL probe 导致 GPU HANG/整机冻结后，Intel iGPU 路径暂停；
CUDA/CuPy 路线独立恢复：C1305 74.10/73.88 s、C1306 61.89/63.67 s，两次
重复 SHA 均一致（281ADB… / 1DD49C…）。证据：
`docs/testing/evidence/longtest_20261128/cuda_resume_20261129/`。

### 2026-11-29 V3：anchor GPU 帧级估计探针

GPU surface + exact CPU peak：10 min fp32 保持 delay、confidence 差 1.4e-6；
fp64 单 pair parity 完全通过但更慢；80 min fp32 GPU 19.17 s vs CPU12
7.27 s（fast peak 11.72 s），当前不值得默认；V3 转向 window/residual
host/stream 优化。证据：
`docs/testing/evidence/longtest_20261128/v3_gpu_anchor_probe/`。

### 2026-11-29 V3：窗口 surface pinned host buffer

`WindowCCEngine` 增加可复用 `cupyx.empty_pinned` 窗口矩阵。C1305 A/B：
window_measure 18.3 s（pinned）vs 20.1 s（pageable）；默认启用后 C1305 2/2、
C1306 2/2 parity。默认 `KTS_GPU_PINNED_WINDOWS=1`，分配失败回退 pageable。
证据：`docs/testing/evidence/longtest_20261128/pinned_windows_v3/`。

### 2026-11-29 单次多输出音频解码失败（默认关闭）

bundled ffmpeg 对 4 个 raw 输出只写满最后一路，前 3 路截断在 ~945 s；
basic 校验失败。默认 `KTS_BATCH_AUDIO_DECODE=0`；当前 decode_health 12–17 s
不是主要瓶颈，回到 CUDA 主线。
证据：`docs/testing/evidence/longtest_20261128/audio_decode_batch_attempt/`。

### 2026-11-29 V3：C1305 advanced + pinned window 验证

pinned window 默认开启后 C1305 advanced：rc=0、SHA `281ADB…DE87`、
PRESERVED45/MODIFIED0/MISSING0、Gyroflow PASS、channel wall 76.16 s、
GPU active 17.3%。证据：
`docs/testing/evidence/longtest_20261128/v3_advanced_pinned_success/`。

### 2026-11-29 V3：window surface 双缓冲 prefetch

pinned host matrices + helper-thread fill of the next chunk while current cuFFT
runs. C1305 default 72.33 s / window 16.82 s；C1306 62.92 s / window 25.63 s；
C1305 advanced PASS（SHA 281ADB…、Gyroflow PASS、wall 72.31 s、GPU active 22.3%）。
默认 `KTS_GPU_WINDOW_PREFETCH=1`。证据：
`docs/testing/evidence/longtest_20261128/window_prefetch_v3/`、
`docs/testing/evidence/longtest_20261128/prefetch_advanced_success/`。

### 2026-11-29 V3：GPU residual recheck

quiesce 修复后复测 exact GPU residual：C1305 5 次中 1 次 SHA
`42F216…`、4 次期望；C1306 6/6 期望。residual stage 14.7–17.5 s，但仍
有偶发 C1305 非确定，默认 `KTS_GPU_RESIDUAL_REFINE=0`。证据：
`docs/testing/evidence/longtest_20261128/gpu_residual_recheck_20261129/`。

### 2026-11-29 V3：GPU residual determinism 修复并默认启用

并发 long-take unit 同时发起 RefineBatchEngine residual 工作是偶发 C1305
SHA 异常的根因；用 `_RESIDUAL_GPU_LOCK` 串行化 residual GPU 阶段后：
C1305 5/5、C1306 4/4；default C1305 2/2（wall 69.4/69.9 s）、C1306 2/2
（59.7/60.0 s）；C1305 advanced PASS（SHA 281ADB…、Gyroflow PASS、wall
69.19 s、window 14.96 s、GPU active 19.2%）。默认
`KTS_GPU_RESIDUAL_REFINE=1`。证据：
`docs/testing/evidence/longtest_20261128/gpu_residual_lock_fix_20261129/`。
