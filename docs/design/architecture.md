# 架构总览 — 1KeyTranscoder 端到端数据流

> **本文档的定位。** 项目此前没有任何一份**描述实际代码如何串起来**的架构文档：
> `README.md` 讲用法与特性，`docs/design/*` 讲各子系统的设计决策，
> `docs/evaluation/*` 讲后端选型评估，但"一个文件从输入目录走到输出目录，
> 中间经过哪些模块、按什么顺序、失败时发生什么"此前只存在于代码里。
>
> 本文档据**主分支 `main` 的实际代码**写成（逐文件核对了函数与行数），
> 不是设计意图的复述。凡是与代码不一致的历史说法，以本文档为准，
> 并已在 §11 列出。
>
> **适用范围**：`v0.7.1` 的已发布行为见 §6.1；`v0.8.0`（tag `v0.8.0`）的内容见
> §6.2–§6.6。**v0.9.24 的入口变更（`--remux --channel-sync` 取代透明模式、
> fast restore 成为唯一 Sony 容器恢复路径）见 §1、§1.1、§5.3 与 §6。**
> 改动入口或管线时请同步更新本文档。

> **v0.9.24 补充**：remux/编码的 fast-restore 落盘前会由
> `preservation/creation_times.py` 把源 `mvhd`/`tkhd`/`mdhd` 的
> creation/modification time 写回输出（GPAC 默认写 mux 时刻），使同一输入
> 的两次 remux 输出整文件 SHA256 一致。Gyroflow 校验默认超时 3600 s，
> 导出子进程以 BELOW_NORMAL 优先级运行并默认保留最后 2 个逻辑 CPU
> （`KTS_GYROFLOW_AFFINITY`/`KTS_GYROFLOW_PRIORITY` 可调），避免全片导出
> 把整机 CPU 打满卡死；可用 `KTS_GYROFLOW_MAX_BYTES` 在批量场景跳过超大
> 文件的消费者校验。结构/载荷校验始终覆盖全文件。

---

## 1. 入口与模式分流

| 入口 | 作用 | 关键差异 |
|---|---|---|
| `1kt.py` | **薄进程入口**（v0.9.24 起）：转调 `production/run.py::main()`，退出时清理控制台/DJI staging | 自身不含管线逻辑 |
| `production/run.py` | **主入口编排**：参数解析（`production/cli.py`）后的模式分流与正常转码管线 | 需要编码器；走完整 probe→分类→编码→保留→验证 |
| `scripts/watchfolder.py` | 轮询批处理 | 只负责轮询与转调，不含管线逻辑 |

`production/run.py::main()` 在解析参数后按模式分流（顺序：`--repair` →
`--remux` → 正常转码），这是全文最重要的结构事实：

```text
1kt.py（薄入口）
 └─ production/run.py::main()      ← argparse 在 production/cli.py::parse_args()
     ├── --repair  →  production/repair_mode.py::repair_main()  ← 归档成品修复（不重新编码视频）
     ├── --remux   →  core/remux.py::remux_main()              ← 唯一无损容器入口（v0.9.24）
     └── 否则      →  正常转码管线（§3；编码实现 production/encode.py）
```

**三个分支不共享编码逻辑。**

* `remux_main()`（`core/remux.py`）**不编码视频**：重建容器、去掉 padding，
  视频/音频/元数据轨 stream copy；`--channel-sync` 是**可选**音频对齐
  （`applied` 时只替换 fixed 轨，其余终态音频 no-op）。Sony 容器元数据恢复
  只走 `preservation/fast_restore.py`。它不读档位 JSON，也不需要编码器可用。
* `repair_main()` 修复已产出成品，同样不重新编码视频。
* 正常管线才解析 `--encoder` / 档位 JSON / 能力探测；编码实现位于
  `production/encode.py`，管线编排位于 `production/run.py`。

> **v0.9.24 模块拆分**：原 `1kt.py` 的 argparse 移到
> `production/cli.py`、模式分派与编码管线编排移到 `production/run.py`、
> 编码实现移到 `production/encode.py`、repair 模式移到
> `production/repair_mode.py`、DJI 渐进 staging 的进程级清理移到
> `production/dji_stage.py`、默认后端自动选择移到 `core/autoselect.py`。
> `1kt.py` 只剩进程入口与退出清理。
>
> 同一轮**仓库布局整理**：配置 JSON 从根目录移到 `configs/`，辅助脚本
> （`watchfolder.py` / `archive_repair.py` / `dji_join.py`）移到 `scripts/`，
> release 构建/校验日志移到 `release/logs/`；根目录只剩程序入口/文档/许可/
> 版本文件。见 §12 文件地图。

> v0.9.24 起旧 `--channel-sync-transparent` 开关已删除（旧命令直接未知参数
> 错误，无隐藏别名）；其“只改音频、不碰视频”的透明能力并入
> `--remux --channel-sync`。`--channel-sync` 本身仍是“改音频”，`--remux`
> 是“只重建容器、不编码视频”，两者组合即旧的透明预处理语义。

### 1.1 `--remux`（唯一无损容器入口）

```text
remux_main()
 ├─ 源分类          Sony XAVC (rtmd) / DJI (djmd|dbgi|tmcd) / generic（仅组合）
 ├─ --dji-join      ProgressiveStager 无损连接分段（渐进 staging）
 ├─ --channel-sync  run_channel_sync()
 │                    applied         → 仅 fixed 轨重生成；其它轨 stream copy
 │                    非 applied 终态  → 音频 no-op，容器照常重建
 ├─ 容器重建
 │                    Sony    → preservation.fast_restore（in-place 优先 →
 │                              copy 兜底；两条都失败 = 文件失败）
 │                    DJI     → GPAC 原生轨道复制（flat 落盘，保留 djmd/dbgi/tmcd）
 │                    generic → GPAC 原生轨道复制（flat 落盘，仅 --remux --channel-sync）
 ├─ 校验            Sony/DJI: --check 三档；generic: 固定硬校验；异步单 verifier 槽
 │                   失败删产物 → 重试一次 → failed
 └─ 收尾            XML sidecar（Sony/DJI 且未 --no-metadata）/ --jobs / --keep-work
```

- `--remux` **总是重建容器**（去 padding）：不存在“全部已对齐 → 字节拷贝
  源文件”或“文件级失败 → 源文件原样拷贝”的路径；
- **源类型**：Sony XAVC、DJI 由流特征**自动识别**（DJI 不需要 `--dji-join`
  即可重建未分组单文件）；非 Sony/DJI 的 MP4/MOV（generic）**仅
  `--remux --channel-sync` 组合启用**，`--remux` 单独仍明确拒绝；
- `--no-metadata`：Sony/DJI 剥元数据/数据轨，校验降为容器/帧 + 音频流；
  generic 忽略该开关（保留非音视频轨）。与 `--channel-sync` 组合时先对齐
  音频、再剥元数据/数据轨；
- `--remux --audio-plan` 仍被拒绝；`--jobs` 只控制 remux 工作槽位，音频
  测量有进程级全局 gate=1；`--keep-work` 保留
  `<output>/.1ktwork/<job_id>/`（含 channel_sync JSON/音频中间文件/validate）；
- 旧的多趟 GPAC 元数据恢复链（`-new` → `-ref`(reconstruct) → `-flat` →
  `-brand` → uuid 插入 → item_type 补丁）**已弃用，不再被任何生产路径
  调用**；`place_final` 的 MOV→MP4 单趟容器转换是既有落盘步骤，不属于
  该恢复链，未删除。

---

## 2. 后端解析：谁决定用哪个编码器

`production/run.py::main()`（v0.9.24 起；原 `1kt.py`），优先级从高到低，
**四种来源互斥**：

```
1. --config <file>            → 以 JSON 里的 "encoder" 字段为准
                                 （若同时给了 --encoder 且不一致 → 直接报错，不猜）
2. --encoder <name>           → 显式指定
3. --experimental-multihw     → 自行探测 NVENC+QSV（跳过默认自动选择，省一次探测）
4. 都没给                      → resolve_default_backend() 能力优先自动选择
```

> **配置文件位置（v0.9.24）**：档位/缩放 JSON 位于 `configs/`
> （`configs/x265.json`、`configs/x265_scaling.json`、`configs/nvenc.json` …）。
> `core/config.py::resolve_config_file()` 解析顺序：显式 `--config` 的绝对路径
> 按原样、相对路径先相对项目根、再找 `configs/<name>`；默认档位 JSON 先找
> 项目根（向后兼容旧布局）、再找 `configs/`。根目录不再存放配置 JSON。

第 4 条是 **v0.6.2 的行为变更**，必须说清楚：

```python
AUTOSELECT_ORDER = ("nvenc", "qsv")          # core/autoselect.py
HW_AUTOSELECT_FALLBACK = "x265"              # core/autoselect.py
```

* 依次探测 NVENC → QSV，**每个后端都要求 `--check-features` 真的成功并报出
  HEVC 编码能力**（`core/autoselect.py::hw_encoders_available()`）。探测与执行
  用的是同一个探针，所以"自动选中的"与"跑得起来的"不可能不一致。
* 都不可用 → `x265`。
* `--no-hw-autoselect` → 直接 `x265`，**不做任何探测**（恢复 v0.6.1 及更早行为）。

### 2.1 "硬件路径永不回退软件"到底约束什么

这句话在本项目里有**三个不同的层次**，历史上被混用过：

| 层次 | 规则 | 实现位置 |
|---|---|---|
| **后端选择** | 自动选择可以选到 x265（因为压根没有硬件后端） | `resolve_default_backend()` |
| **单次运行** | 一旦选定硬件后端，**轨道内**绝不改成软件编码 | `hw_encode_with_fallback()` |
| **硬件解码/格式转换** | **两条独立路径**：`x265`/`svtav1` 走 FFmpeg 原生 NVDEC/QSV，且 decode plan 会按编码目标格式用 `scale_cuda`/`vpp_qsv` 在 GPU 内完成 chroma/bit-depth 转换后再 `hwdownload`；`nvenc`/`qsv` 走各自编码器的 `--avhw` 读端（NVEncC/QSVEncC 在 CUDA/QSV 表面内做 output-csp/output-depth）。白名单外或探测不兼容时出声退到软件解码（4:2:2 10-bit 的 FFmpeg 硬解在现役 CUDA/QSV 上不可用，会明确记录原因） | `encoders/hwdecode_ffmpeg.py`（FFmpeg 侧）、`encoders/hwdecode.py`（rigaya 侧）、`core/batch_hw.py` |

第三行是当前的实际状态，注意它与 v0.7.0 的差别：**解码器选择与编码器选择
解耦**，两条路径各自的硬件优先策略都是内建行为，不再有 `--hw-decode` 开关；
而且 rigaya 的 `--avhw` 需要 **patched 构建**，缺失时该路径为 `not_proven`
（软解），不是"不可用即失败"。细节见 §8。

### 2.2 三级降级梯（`core/batch_hw.py:245 hw_encode_with_fallback`）

硬件后端在**同一后端内部**降级，而不是降级到软件：

```
能力驱动的降级（静默，前置，出 WARNING）
    plan_initial_format() 按后端实测能力决定输出色度/位深
    4:2:2 / 10bit 不被支持时 → 降级并告警；--no-downgrade 则直接 FATAL
        ↓
运行期失败时逐级走 rungs（每一级出 WARNING）
        ↓
读端失败 → MP4Box strip 兜底（只用一次）
```

返回值是 `(warnings, final_format)`；致命错误抛 `RuntimeError`，由调用方
记入失败清单，**不会**静默改用 x265 重编。

格式决策本身**只有一份实现**：`encoders/format_policy.py::plan_output_format()`。
硬件降级梯、x265 的 `-pix_fmt`、SVT-AV1 的 AV1 420/10 规划都调用它；
软件路径在编码前输出同样的 `[FORMAT-PLAN]` / `FORMAT_PLAN` 日志
（2026-11-16 对齐）。因此“换个后端”不会改变是否降级，只改变编码器参数与速度。

---

## 3. 正常转码管线

```
production/run.py::main()        （v0.9.24 起；1kt.py 只是薄进程入口）
  │
  ├─ 1. 工具链解析                find_executable / verify_executable（ffmpeg/ffprobe/GPAC/Gyroflow）
  ├─ 2. 参数校验                  output 不得位于 input 之内（production/run.py）
  ├─ 3. 后端解析                  §2
  ├─ 4. 档位校验                  JSON 必须含全部 PRESETS（UHQ/HQ/SMALL/SMALLER/FAST）
  │
  ├─ 5. 发现源文件                core/paths.py discover_sources()
  │        jobs 调度              --jobs 1 | N | auto（core/batch_hw.py AdaptiveJobs:1581）
  │
  └─ 6. 逐文件 process_file_hw()（core/batch_hw.py:1415）
          │
          ├─ probe_source()            core/probe.py：编码/分辨率/位深/色度/帧数/音轨/流清单
          ├─ 源识别                    is_sony_source() / is_dji_source()（batch_hw.py:1323/1332）
          │
          ├─ 三条源专用路径（互斥）：
          │     encode_one_sony_hw()      batch_hw.py:619   ← Sony：保留管线
          │     encode_one_dji_hw()       batch_hw.py:1045  ← DJI：保留管线
          │     encode_one_hw_classic()   batch_hw.py:857   ← 其它：经典转码
          │
          ├─ hw_encode_with_fallback()     §2.2 三级降级梯
          ├─ --channel-sync                core/channel_sync.py（§6，可选前置）
          └─ 验证                          --check basic|advanced|full（§7）
```

`production/run.py` + `production/encode.py` 仍是**薄编排器**：Sony/DJI 的
硬件批量逻辑在 `core/batch_hw.py`，`production/encode.py` 里的
`encode_one_*` 系列是 **x265/SVT-AV1 显式手动路径**，永不自动选中。
**但"显式手动"不等于"低人一等"**：
输出格式统一走 `encoders/format_policy.py`，元数据保留决策统一走
`preservation/policy.py`，软件路径与硬件路径的 `FORMAT_PLAN` /
`META_POLICY` 日志契约一致（2026-11-16 对齐）。两条路径的差别只剩
中间文件与容器重建实现，不再是"是否保真/是否保留元数据"的差别。

---

## 4. 源识别：两套机制，别混用

| 机制 | 位置 | 判据 | 用途 |
|---|---|---|---|
| **相机源识别** | `batch_hw.py:1323/1332` | 流清单特征（rtmd/djmd 等数据流） | 决定走哪条**保留管线** |
| **效率分类** | `core/source_classifier.py` | 归一化 OB（bits per pixel-frame） | 决定**缩放规则** |

效率分类阈值来自 `configs/x265_scaling.json` / `configs/svtav1_scaling.json` 的
`classification` 段（默认 `low_max=0.12`、`high_min=0.25`）：

```
INTRA_LIKE            仅当 codec 命中 intra_like_codecs（ProRes/DNxHD 等）
                      —— H.264/HEVC 在本阶段**永不**被判为 INTRA_LIKE
LOW_BITRATE_LONG_GOP  norm <  low_max
NORMAL_LONG_GOP       low_max <= norm < high_min
HIGH_BITRATE_LONG_GOP norm >= high_min
```

> 注意 `normalized_ob` 对 H.264/HEVC 只是**启发式效率指标，不是 GOP 检测**。
> 代码注释明确写了这一点；不要把它当码流结构分析用。

---

## 5. 元数据保留：Sony 与 DJI 是两条独立管线

| | Sony | DJI |
|---|---|---|
| 载荷 | **rtmd** 数据流（逐帧陀螺仪/镜头）、**nrtm** 镜头配置文件、**PROF/USMT** uuid box | **djmd** 数据流（运动四元数）、**dbgi**、**tmcd** 时码 |
| 消费端校验 | — | **Gyroflow** 逐帧四元数比对 |
| 实现 | `preservation/sony.py` + `preservation/pipeline.py:run_sony_pipeline()` | `preservation/dji.py` |
| 容器重建 | **fast restore**：`preservation/fast_restore.py`（in-place 优先、copy 兜底；旧多趟 GPAC 链已弃用，见 §5.3） | GPAC（`preservation/gpac.py`）原生轨道复制 |
| 低位解析 | `preservation/isobmf.py`（752 行，自建 ISO-BMF 读写） | 同 |

### 5.0 决策必须同源（2026-11-16 对齐）

`preservation/policy.py::resolve_metadata_plan()` 是 **唯一**的保留策略
决策入口，硬件路径（`core/batch_hw.py`）与软件路径（`production/encode.py`，
原 `1kt.py`）都调用它：
同一套 Sony/DJI 检测、同一优先级（`--no-metadata` > 分段连接强制保留 >
`--preserve-metadata` > DJI Action 默认），同一组 `META_POLICY` 日志。
后端只决定“保留载荷如何重建容器”，不决定“是否保留”。

> 历史问题：这两段决策曾在 `batch_hw.py` 与主入口（现
> `production/encode.py`）各写一份，属于
> legacy 重复实现；已合并，见 `preservation/policy.py` 及 L1 用例
> `metapol:`。

### 5.1 Sony 管线的幂等/续跑设计（`preservation/pipeline.py:79`）

```
1. 抽取元数据 bundle → work_dir/metadata/manifest.json
      manifest 存在且 movie_timescale>0 且音轨列表完整 → 复用（跳过抽取）
      （旧 POC manifest 缺这些字段 → 视为不可用，重新抽取）
2. 视频编码（由调用方注入 encode_video 回调）
3. 用 bundle 重建容器，恢复 XAVC brand（**v0.9.24：容器层由 fast restore
   补齐**——GPAC 平铺写最终文件，`preservation.fast_restore` 一次顺序读写
   重建 ftyp/root-uuid/meta/tref/音频 sample entry；in-place 优先、copy
   兜底；失败即该文件失败，不再回退多趟 GPAC 链）
4. 写出 work_dir/final/output.mov + report.json
5. 续跑判定：仅当 report.json 里 structural_success == True 才认为完成
      —— 失败运行的缓存报告**不得**阻止重试
```

### 5.2 codec 对保留策略的影响（重要边界）

`run_sony_pipeline(codec=...)` 接受 `"hevc"` 或 `"av1"`：

| codec | 元数据保留 | XAVC tag |
|---|---|---|
| `hevc` | 全量 | **恢复 XAVC brand**（合规路径） |
| `av1` | 全量（rtmd/nrtm/uuid） | **按策略不打** —— AV1 不在 XAVC 规范内 |

AV1 统一输出 4:2:0/**10-bit**（NVENC AV1 / QSV AV1 / SVT-AV1 三个后端
格式一致，2026-11-16 对齐）；非 4:2:0 源会 WARNING 后降采样。  
**2026-11-20 起统一输出策略**：所有编码路径默认输出 **10-bit**（不论源文件
色深），色度默认**跟随输入**；后端不支持源色度时才能力降级到 4:2:0。
显式覆盖：`--output-depth {8,10,12}`、`--output-chroma {420,422,444}`；
**mono 源/输出明确不支持**。NVENC HEVC 的 4:4:4 规划会使用
`--profile main444 --output-csp yuv444`；QSV/AV1 对不支持的手动色度明确报错。
视频中间文件位置也不同：HEVC 用 `video/encoded.mov`，AV1 用 `.mp4`
（ffmpeg 9 的 MOV muxer 不接受 AV1）。

### 5.3 Sony 容器恢复：fast restore 是唯一路径（v0.9.24）

历史上 Sony 容器恢复走多趟 GPAC 链：`-new` mux → `-ref`(reconstruct) →
`-flat` → `-brand` → uuid 字节插入 → item_type 补丁。每一步都整文件重写，
50 GiB 素材上实测 `-ref` 单步 17 分钟推进不到 1 GiB，长镜头素材不可用。

v0.9.24 起**全部 Sony 容器元数据恢复统一走 `preservation/fast_restore.py`**
（入口编排在 `preservation/transparent_restore.py::restore_sony_container`）：

```text
GPAC -new -flat 写最终文件（brand 选成与源 ftyp 等长）
        ↓
fast_restore_inplace（只补 ftyp/moov/uuid/file-meta/音频 sample entry，
                     mdat 不动）
        ↓ 不适用/失败
fast_restore_from_stage（一次顺序读写重建整个容器）
        ↓ 失败
文件失败（不再回退多趟 GPAC 恢复）
```

> 若源 ftyp 无法调成与 stage 等长，跳过 in-place 直接走 copy 兜底；两条
> 快速路径都失败即该文件失败。

- **编码路径**（`preservation/pipeline.py::run_sony_pipeline`）、**remux 的
  Sony 分支**（`core/remux.py::remux_one`）、**repair 的透明重封装路径**
  （`scripts/archive_repair.py` 注入 `core/channel_sync.py` 的
  `restore_metadata` 钩子）都走这条路径；AV1 编码用
  `ftyp_from_source=False` 保留 stage 的 `av01` ftyp（元数据照常恢复，但不把
  源 XAVC brand 写回 AV1 成品）。
- 源本身没有 Sony 容器元数据（uuid/file-meta）时，恢复入口返回 `None`，
  调用方直接用 plain mux 落盘（没有东西可恢复，不是失败）。
- `preservation/transparent_restore.set_fast_restore_mode()` 保留为兼容垫片
  （v0.9.24 起不再改变行为）。
- 边界：`place_final` 的 MOV→MP4 单趟容器转换是既有的编码产物落盘步骤，
  **不属于**上述多趟“元数据恢复链”，未删除。

---

## 6. 音频延时补偿（channel-sync）

`core/channel_sync.py`（1038 行）+ `core/sync_estimate.py`（786 行）+
`core/mp4_channel_sync.py`（369 行）+ `core/sync_fix.py`。

P1 设计见 `docs/design/channel_sync_p1.md`，实现要点：

* **适用布局**：多流单声道 PCM（无线麦 CH1/CH2 + 有线 CH3/CH4），
  48k / 96k 支持，**44.1k 显式拒绝**；2ch/1ch 布局默认不对齐。
* **测量**：逐文件 GCC-PHAT 测各通道相对锚点的固定观测时差；
  锚点候选回退 `CH3 > CH4 > CH1 > CH2`。
* **修正**：**纯整数样本移位**，尾部补零保全长；**不做**漂移 resample、
  **不做**分数 sinc。
* **轨道级降级**：空轨 / 低置信 / 非恒定 / 超窗轨保持 `untouched`，
  **不阻止**其它健康轨同步（部分成功是设计行为）。
* **质量门**：门不过或复检超差 → 该轨原样 + 警告。
* **两个入口共用同一实现**：编码路径（`--channel-sync`；对合格布局默认
  自动启用）与无损容器路径（`--remux --channel-sync`）都调用
  `core.channel_sync.run_channel_sync`。旧 `--channel-sync-transparent` 已
  在 v0.9.24 删除，其透明重封装能力并入 `--remux --channel-sync`。
* **remux 下的 no-op 语义**：remux 路径中除 `applied` 外的终态
  （`already_aligned` / `not_eligible` / `two_channel_only` /
  `mixed_audio_skip` / `measure_failed` / `tool_missing`）都只让**音频**
  no-op（保持源音频），容器仍照常重建；不存在“回退源文件拷贝”的路径。
  `applied` 时仅 fixed 轨重生成，untouched/already_aligned 轨 stream copy。
* **长镜头时变后备**：恒定偏移门不过时自动走 `core/long_take` 的时变编排，
  报告记 `long_take.path=time_varying`；显式 `--channel-sync-tv*`（opt-in
  逐窗修正；缺 `--channel-sync-tv-policy` / `--channel-sync-tv-coordinate`
  时 channel-sync 以 `tv_not_configured` 拒绝该时变路径、音频保持原样）与
  默认自动后备**不互斥**。
* **并发**：音频测量是进程级全局 gate=1（同一时刻只测一个文件；测量内部
  自带估计进程池），`--jobs` 不会放大音频分析并发。
* 阈值集中在 `core/channel_sync.py::DEFAULTS`。
* 真实素材标定：`tests/fixtures/channel_sync/a7m5_real_137_baseline.csv`
  （137 段 A7M5 冻结基线）。

---

## 6.1 音频模型与 PCM 处理（v0.7.1 Phase 1 + Phase 2 + Phase 3A + Phase 3B + RC1）

**这一层不参与任何生产决策**：默认路径上没有任何调用方，也不产生 ffmpeg
命令。它的存在是为后续音频能力（选择 / 通道映射 / 混排 / WAVE 导出 /
MP4 音轨保留）提供一个稳定、可测试、可序列化的中间模型，并把 Phase 3 起的
PCM 处理放在一条**独立的执行链**上。

```
probe_source() 的 raw stream dict（每来源一次）
      │
      ▼
core/audio_probe.py            ← Probe 适配层（不新增 ffprobe 调用）
      │  build_audio_streams() / audio_probe_of() / audio_probe_from_file()
      ▼
core/audio_models.py           ← Model 层（纯数据，不导入项目内任何模块）
      AudioSource ─► AudioStream ──channels()──► AudioChannel (+ AudioSyncResult)
           │              │
           │        AudioTrackBuilder / AudioSourceBuilder
           │              ▼
           │        AudioTrack ──► AudioPlan
           ▼                              │
core/audio_plan.py            ← 规划层（Selection → Mapping → Validation → Spec）
      AudioPlanner ─► AudioOutputTrack ─► AudioMapSpec（dry-run，不执行 ffmpeg）
      ▲
      │  ChannelSyncReport.apply_to()  ← 只**读取** core/channel_sync 的报告 dict
      │
core/channel_sync.py           ← Sync 层（算法与阈值**零改动**）

──────────── Phase 3：执行链（只有显式调用 run_audio_render 才进入） ────────────

AudioPlan
      ▼
core/audio_timeline.py   AudioTimeline / RenderPolicy  ← **唯一**时长·EOF·offset 权威
      ▼
core/audio_pcm.py        AudioPCMReader                ← ffmpeg → canonical float32
      ▼
   ┌──┴─────────────────────────────┐
   │ 无混音意图                      │ 有混音意图 (mix_buses / mix_mode)
core/audio_route.py               core/audio_mix.py
   AudioRouter (1:1 纯搬运)          AudioMixer (Σ sample × gain, float32)
   └──┬─────────────────────────────┘
      ▼
core/audio_wav.py        WavExporter                   ← RIFF / PCM16·24·32 / float32
      ▼
core/audio_process.py    AudioOutputSpec + 处理图编排（run_audio_render）
```

**同一张图, 只换节点**: `AudioRouter` 与 `AudioMixer` 暴露相同的"逐块
float32 输出"接口, 因此 `WavExporter` 完全不需要知道自己在写路由结果还是
混音结果（WAV 与 Mixing 解耦）。

### 6.1.1 四个概念 + 三维身份

| 概念 | 定义 | 例子 |
|---|---|---|
| **source** | 一个物理音频来源（文件） | `camera.mp4` / `recorder.wav` |
| **stream** | 来源内的一条音频流 | `camera` 的容器 `index=2` |
| **channel** | 流内声道的物理位置（0-based） | `camera:s2:c2` |
| **track** | 逻辑输入轨 = (stream, channel 集合) | `channel_indices=[0,1,2,3]` |
| **output track** | 输出中的一个逻辑音频单元 | `out0` ← `camera:s2:c2` |

声道身份是**三维**的：`source_id + stream_index + channel_index`，字符串形式
`{source_id}:s{stream}:c{channel}`。**跨来源同名不碰撞**
（`camera:s0:c0` ≠ `recorder:s0:c0`）。

`audio_position`（来源内 0-based 音频序号 = `-map N:a:M` = channel_sync
报告的 `stream`）与容器 `stream_index` 是**两个字段**，绝不混用。

### 6.1.2 关键性质（测试已钉住）

1. **4CH 流不塌缩**——per-stream 建 1 个 track，但 4 个 `AudioChannel` 独立
   保留，`select_channels([2])` 可取单通道；
2. **同步不改身份**——`AudioChannel.sync` 写入（或经 selection/mapping）后
   `source_ids` 仍是完整的 `source:sN:cM` 链；
3. **未知即未知**——`channel_layout` 为空时按 `C0/C1/…` positional 命名，
   `sample_format` 缺失为 `unknown`，`role` 恒为 `unknown`（只能显式赋值）；
4. **WAV 不是另一套模型**——`AudioSourceType(media|wav|external)` 只影响
   读取方式，产出的都是同一套 `AudioStream` / `AudioChannel`；
5. **Selection ≠ Mapping ≠ Mixing**——选择决定"保留什么"，映射决定"按什么
   顺序输出"，两者都不做任何样本运算；任何 "N 源声道 -> 1 输出声道"
   返回 `audio_mix_not_supported`（本模块不存在增益/求和代码路径）；
6. **`AudioPlan` 默认计划可识别**——`is_default` 为真（全选 + `derived`
   映射 + `preserve_original`）时生产路径才继续走旧行为。

### 6.1.3 Validator reason codes（稳定契约）

`audio_source_not_found` / `audio_stream_not_found` /
`audio_channel_not_found` / `audio_source_duplicate` /
`audio_mapping_output_order` / `audio_mapping_not_selected` /
`audio_mapping_incomplete` / `audio_mix_not_supported`。
`build_map_spec(plan)` **不抛异常**（返回 `executable=False` + `errors`），
`require_audio_map_spec()` 才抛 `AudioValidationError`。

### 6.1.4 执行规格策略（§13 的两档）

| 情况 | 判定 | `AudioMapSpec.strategy` |
|---|---|---|
| 完整 stream 原样保留 | 输出段恰为某条流的完整且自然顺序全通道 | `stream_copy`（可 `-map` + `-c:a copy`） |
| 只取流内部分 channel / 重排 | 其余 | `channel_filter`（需声道过滤） |

k 条 mono 流的任意重排**仍是** `stream_copy`（每条流被整体保留，只是
`-map` 顺序不同）。本阶段只生成策略分类与身份，**不生成 filtergraph
字符串**、不执行 ffmpeg。

### 6.1.5 默认路径

`-map 0` + `-c:a copy`（经典路径）与 GPAC 音频复制（Sony/DJI）**未改动**：
`AudioPlan = None` 时行为与 v0.7.0 完全一致。外挂来源的跨媒体时间对齐、
Mixing、selective MP4 retention、重采样与漂移校正**均未实现**。

### 6.1.6 AudioTimeline：时长 / EOF / offset 的唯一权威（P3A）

`AudioRouter` / `WavExporter` / （P3B 的）Mixer **都不得**自行决定 EOF 或
输出长度；三者只消费 `core/audio_timeline.AudioTimeline`。

| 项 | 规则 |
|---|---|
| render window | `RenderPolicy.UNION`（**P3A 唯一启用**）= 参与输出源 timeline 的并集；`INTERSECTION` 为预留，显式给会 `audio_timeline_invalid` |
| duration 解析 | 显式 duration → source/stream duration 事实 → 按 policy 推导 → 否则 `audio_duration_unknown` **拒绝**（不用 file_size/bit_rate 猜） |
| 短 source | EOF 之后补 **`float32 0.0`**（不循环、不复制末样本、不写 NaN），长 source **不**因此截断 |
| 输出长度 | 严格 `= frame_count`（sample-accurate）；`chunk_frames` 不影响结果（回归钉 `byte-identical`） |
| 采样率 | 同一 render 必须同采样率，否则 `audio_sample_rate_mismatch`（**不偷偷 resample**） |
| offset | `timeline = source − offset`（**实测**确定：channel_sync 对晚到轨 → `shift_samples=+960`，修正后互相关 lag = −960）；只有 `status=success` 的固定整数 offset 被应用 |
| metadata 冲突 | 实际解码样本数是最终事实；不一致记 `audio_duration_metadata_mismatch`，派生窗口按实际重算 |

### 6.1.7 PCM 处理链要点（P3A）

* `core/audio_pcm.AudioPCMReader`：只消费既有 `AudioStream`，**不新建 ffprobe
  parser**；解码落 raw 临时文件后分块读（峰值内存 ≈ 1 chunk）。canonical 内部
  格式 = **float32**，线性 PCM 归一化到 `[-1,1]`（s16 ×2⁻¹⁵ / s24 ×2⁻²³ /
  s32 ×2⁻³¹ / f32 原样）。
* ⚠️ 解码命令带 `-af channelmap=0|1|…|N-1`：ffmpeg 默认按**声明布局**重排/下混
  （实测 4 声道 + `quad` 会把 FC/BC 折进 BL/BR），identity channelmap 强制
  "按位置逐声道复制"——**不插值、不混合、不改增益**。
* `core/audio_route.AudioRouter`：**1 输出声道 = 1 源声道**，纯搬运；按块只读所需
  源区间（按流合并），无重复 decode；**不存在**样本级相加路径。
* `core/audio_wav.WavExporter`：头部按实际字节数回填；≥3 声道写
  `WAVE_FORMAT_EXTENSIBLE`（含 channel mask），1/2 声道写经典头；自带小型
  writer（标准库 `wave` 无法表达 24-bit / IEEE float）；**不实现 mixing**。
* 命名集中在 `AudioOutputSpec` / `default_wav_name()`，同名冲突 `-2` 后缀不覆盖。

### 6.1.8 Phase 3A 的 reason codes（新增，稳定契约）

```text
audio_sample_rate_mismatch      audio_timeline_invalid
audio_negative_render_duration  audio_sync_offset_invalid
audio_duration_unknown          audio_duration_metadata_mismatch
audio_duration_explicit_invalid audio_decode_failed
audio_pcm_format_unsupported    audio_pcm_short_read
audio_output_invalid            audio_route_offset_unknown
audio_wav_write_failed          audio_mix_invalid
```

Phase 2 的 `audio_*_not_found` / `audio_mapping_*` / `audio_mix_not_supported`
语义不变：`build_audio_map_spec()` 仍以 `audio_mix_not_supported` 拒绝
`mix_mode`（`-map` 规格表达不了样本级合成）——它描述的是 ffmpeg argv,
与 PCM 层的 `core/audio_mix.py` **并存不冲突**。

⚠️ **两个 reserved reason code（已定义, 当前生产路径不可达）**：

```text
audio_sync_offset_invalid       # 常量已导出, 但 _effective_offset() 对非法
                                # offset 一律静默回退 0, 从不抛它
audio_pcm_format_unsupported    # audio_pcm 解码路径无此拒绝; 该字符串目前
                                # 由 core/audio_wav.read_wav/parse_wav_header
                                # 以字面量形式发出
```

它们**不是** active runtime error，不应据此编写分支逻辑。

### 6.1.9 PCM 混音：N→1 + gain + peak/clipping（P3B）

`core/audio_mix.py`：`MixBus` → `MixSink` → `MixGain`(源声道 + 线性增益)，
`AudioMixer` 逐块做 `sum = Σ(sample × gain)`。

* **图的选择**: 计划无 `mix_buses` 且 `mix_mode is None` -> `AudioRouter`
  (P3A 纯搬运); 否则 -> `AudioMixer`（`AudioPlan.is_default` 也要求
  `mix_buses` 为空）;
* **不重新定义 EOF**: render window 仍来自 `AudioTimeline`; 某个输入先 EOF
  时该项贡献**静音 0.0**，输出继续（1000 帧 + 400 帧 -> 输出仍 1000 帧）;
* **offset 走同一入口**: `source_to_timeline()`；晚到 60 的轨前移后与另一轨
  在同一 timeline 位置求和;
* **不自动 normalize**: `1.0 + 1.0 = 2.0` 保留并计为 clipping;
  `ClipPolicy` = `detect`(默认, 只统计) / `hard_clip`(显式裁剪) /
  `error`(`audio_mix_clipping`, 不产出文件)。**没有** `AUTO_NORMALIZE`;
* **检波统计** `MixStats`: `peak` / `peak_frame` / `peak_inputs`(峰值逐输入
  分解, Σ = peak) / `clip_count` / `format_clip_count` / `per_output_peak`;
* **增益不写回源声道**: 只在 `MixBus` 输入项上；负增益 -> `audio_mix_invalid`;
* 混音输出声道身份是 `mix{N}`, span 取各输入区间的**交集**
  (`mix_intersection`), 逐输入区间留在 warnings 里。

### 6.1.10 Phase 3B 的 reason codes（新增）

```text
audio_mix_clipping     audio_mix_invalid
```

### 6.1.11 输出权威与执行规格的分工（RC1 冻结）

**输出音频集合与顺序的唯一权威 = `AudioTimeline`**（`output_channel_ids` +
逐 `ChannelTimeline`），**包括混音图产生的 `mixN` 输出身份**。任何"最终写了
哪些输出声道、什么顺序"的问题，答案只在 `AudioTimeline` 一处：

| 图 | 输出身份来源 | 例 |
|---|---|---|
| routing | `resolve_timeline()` → `output_channel_ids` | `camera:s2:c2`（源声道身份） |
| mixing | `mixing_timeline()` → `output_channel_ids` | `mix0` / `mix1`（合成身份） |

**`AudioMapSpec` 不是"没用的遗留物"** —— 它是 **`-map` / stream-copy /
channel-filter 路径的执行规格**，仍然服务于：

```text
完整流原样保留        -> strategy = stream_copy   （-map + -c:a copy）
只取流内部分声道/重排  -> strategy = channel_filter（需声道过滤）
N 源声道 -> 1 输出声道 -> strategy = MIXING        （该路径**不可直接执行**）
```

`strategy == MIXING` 是**明确的转交信号**：`-map` argv 表达不了
`Σ(sample × gain)`，因此该计划必须转入 PCM processing graph
（`core/audio_process.run_audio_render`），而不是被当成"计划非法"。
`AudioMapSpec` 不因此失效：它定义的输出声道顺序由
`audio_plan.effective_mapping()` 提供，`AudioTimeline` 消费的正是同一个函数
（`core/audio_timeline._mapping_refs`），两者**不会分叉**。

⚠️ 两者的差异必须记住：`AudioMapSpec` 描述的是**ffmpeg argv 能做的那部分**；
`AudioTimeline` 描述的是**实际 PCM 输出**。Phase 4 起若需要"最终写进容器的
音频流集合"，读 `AudioTimeline`；若要生成 `-map` 参数，读 `AudioMapSpec`。

### 6.1.12 RC1 冻结边界（明确**不**保证兼容的部分）

以下条目在 v0.7.1-rc1 被显式标注为内部/预留。**不是缺陷清单**，而是
"Phase 4 不得依赖"的边界声明：

| 对象 | 状态 | 说明 |
|---|---|---|
| `AudioPlan.channel_map` / `AudioPlan.wav_outputs` | **reserved / 不保证兼容** | 字段已存在且参与 `is_default`，但**全项目零写入者**；语义未定，Phase 4 不得依赖，也不得据此推断行为 |
| `AudioOutputSpec.kind` | 当前唯一合法值 `"wav"` | 自由字符串、无枚举校验；Phase 4B 引入编码输出时可替换为 typed output-kind 抽象（届时为兼容变更） |
| `AudioMixer.output_format` | **internal** | 仅为"面向 WAV 的混音"提供 `WavFormat.clip_limit()`；Phase 4B 引入编码音频格式时该抽象会被替换 |
| `AudioMixer.frames()` | **INTERNAL** | 产出 `(block, faithful)`，与 `AudioRouter.frames()`（默认只产出 `block`）**契约不一致**；当前靠 `audio_process._iter_blocks()` 适配。不承诺对外稳定 |
| `AudioMixer.render_to()` | **INTERNAL / 当前无调用者** | 保留为便捷入口，无生产调用方 |
| `AudioPCMReader.read()` | **not thread-safe** | 共享 `self._handles` 并使用**绝对 `seek`**；当前 Router/Mixer 串行调用，因此现阶段无问题。Phase 5/6 并行化必须重新设计这一边界（不要直接并发调用） |
| `AudioPlan.notes` | **stable string only** | 只承诺"稳定字符串"（便于日志比对），**不是**结构化的机器可读元数据契约 |

### 6.1.13 序列化字段策略（自 v0.7.1 起）

```text
新增 serialized 字段:
    默认可选 —— 旧 JSON 缺失该键必须照常工作
    为默认值时 **不写出**（保持 schema 紧凑, 减少无意义 diff）

删除 serialized 字段:
    必须递增 AUDIO_MODEL_VERSION（core.audio_models）
    不做 migration framework, 也不静默改写旧 JSON
```

未知键与未知 enum 一律**容错**（`from_dict` 忽略未知键；`_StrEnum.coerce`
未知值回退安全默认），因此旧代码读新 JSON 不会崩，但也不会解释新语义 ——
这是刻意的：**宁可"未知"，不可"猜"**。

---

## 6.2 任意 reference 的延迟矫正（下一个开发周期 · **不属于 v0.7.1**）

> ⚠️ **版本边界**：v0.7.1 已正式发布（tag `v0.7.1` = `e613b07`）。本节描述的是
> **v0.7.1 之后**新增的能力，**不是** v0.7.1 的内容。第六节 6.1.x 与本节互不
> 覆盖：6.1.x 冻结的是 v0.7.1 已发布的行为，本节是新周期的增量。

### 6.2.1 解决的问题与核心原则

v0.7.1 的 PCM 链路能**消费**已经存在的 offset（`AudioChannel.sync` →
`AudioTimeline`），但**不产出** offset：没有任何模块在 PCM 域测量跨来源时差。
文件级 `--channel-sync` 只管**单个文件内**的多条独立 mono PCM 流，且锚点由
`anchor_candidates`（`[CH3, CH4, CH1, CH2]`）候选顺序决定 —— 那是"文件内锚点
回退"，不是"调用方指定任意参考"。

本节新增的正是这一层。核心原则一句话：

```text
Reference is data, not topology.
```

**reference 是"这次同步任务选出来的一路 AudioChannel"，不是 camera /
recorder / stream 0 / sources[0] / 任何预设路径。** "camera → recorder"
只是 `reference="camera:s0:c0"` 的一个具体实例；`reference="recorder:s2:c1"`
同样合法，且**必须**得到数学上一致的结果。

### 6.2.2 数据流

```text
AudioPlan
   │  effective_mapping()  <- 只有被 selection 保留的声道可参与
   ▼
SyncPlan                       core/audio_sync.py
   reference_channel_id        <- 任意 AudioChannel id (显式, 无默认)
   target_channel_ids          <- 不得含 reference; 不得重复
   ├─ reference 自身 offset 恒为 0 (永不被自我修正)
   ▼
estimate_sync()                 逐 target 调 **既有** estimate_pair
   PCMChannelWindow(reader)  ->  两阶段 GCC-PHAT + 相位斜率精估
   │                              (core/sync_estimate, **未改动**)
   ▼
PairSyncEstimate.offset_samples = delay_samples  (方向同 channel_sync)
   │  constant sample offset; 分数部分只记录不插值
   ▼
apply_sync_result() -> AudioChannel.sync
   ▼
AudioTimeline                  <- 唯一 render alignment 权威 (6.1.6/6.1.11)
   ▼
AudioRouter / AudioMixer -> WavExporter
```

**为什么写 `AudioChannel.sync` 而不是直接改 PCM**：那是**既有**的唯一消费
路径 —— `resolve_timeline()` 从 `AudioChannel.sync` 取 `offset_samples` 并执行
`timeline_sample = source_sample - offset_samples`。因此不存在第二个 offset
真相源；同步层只决定"target 在 timeline 上的位置"，真正取样由 PCM 层负责。

### 6.2.3 复用而非重写（`core/channel_sync.py` 未被推翻）

| 关注点 | 既有实现 | 本周期 |
|---|---|---|
| 时差估计 | `core/sync_estimate.estimate_pair`（两阶段 GCC-PHAT + 相位斜率 + 轨迹分类） | **原样复用**：直接对 (reference, target) 调它，`delay > 0 = 目标晚到` 语义不变 |
| 质量门阈值 | `core/channel_sync.DEFAULTS`（`min_usable_frames` / `min_confidence` / `frame_min_rms_dbfs` / `search_window_ms` / `constant_*`） | **同一套标定值**，不另立一套 |
| 整数移位实施 | `core/sync_fix.shift_stream`（`out[n] = in[n + rint(delay)]`） | 不重复实现；本层只产出 offset |
| 文件级锚点管线 | `core/channel_sync.run_channel_sync`（按 `audio_position` 选锚点 + 报告 + 回编码） | **未改动**，与本节并存，各自服务不同场景 |
| PCM 解码 | `core/audio_pcm.AudioPCMReader`（canonical float32） | **同一份样本**：估计与渲染消费同一解码结果，不建第二套解码路径 |

新增的只有三层：**reference selection**（任意 channel 显式指定）、
**measurement plumbing**（`channel_id` → PCM 视图 → `estimate_pair`）、
**timeline application**（结果交回 `AudioTimeline`）。

### 6.2.4 offset 符号（沿用既有实测语义，**不另立一套**）

```text
core/channel_sync : delay > 0 = 目标轨比锚点晚到
core/sync_fix     : 修正 = out[n] = in[n + shift], shift = rint(delay)
core/audio_timeline: timeline_sample = source_sample - offset_samples
                     ^^^^^^^^^^^^^^ 与上式同向
```

因此 **offset 就是 `estimate_pair` 的 `delay_samples`，不需要任何符号翻转**：

```text
fixture: reference 内容 @9600, target 晚到 60 -> 内容 @9660
    测量 delay_samples = +60
    -> AudioChannel.sync.offset_samples = +60
    -> target 内容落到 timeline 9600  ==  reference ✓
```

取整用 IEEE-754 round-half-to-even（与 `int(np.rint(...))` 同一语义），
固定偏差点绝不引入第二套取整规则。

### 6.2.5 坐标不变式（reference 置换）

`off(q | p)` 记"以 p 为 reference 时 target q 的 offset"。更换 reference
后**全体 offset 必须一致平移**（同一 timeline 坐标系）：

```text
反对称:   off(A|B) == -off(B|A)
坐标平移: off(C|B) == off(C|A) - off(B|A)
          ≡ off(C|A) + off(A|B)          (由反对称等价)
```

实测（4 路共享伪噪声，延迟 0 / +60 / −47 / +83；每个 channel 各当一次
reference，全部 sample-exact）：

| reference | A | B | C | D |
|---|---|---|---|---|
| A | 0 | +60 | −47 | +83 |
| B | −60 | 0 | −107 | +23 |
| C | +47 | +107 | 0 | +130 |
| D | −83 | −23 | −130 | 0 |

`reference` 自身恒为 0，且**不写入** `AudioChannel.sync`（不会被二次修正）。

### 6.2.6 明确边界（本周期**不**做）

```text
漂移校正 / resampling / time-stretch / 变速 / 插值 / 分数样本修正
loudness normalization / LUFS / AGC / limiter / compressor / EQ /
降噪 / 频谱处理
音频编码 / MP4 mux / selective MP4 retention / 新 CLI
```

漂移（`drift_ppm` / `constant`）只**检出并报告**，不修正。reference 与全部
targets 必须共享采样率，否则 `sync_sample_rate_mismatch` —— **不偷偷
resample**。没有显式 sync plan 时**不做任何同步**（默认路径不变）。

### 6.2.7 本周期新增的 reason codes（稳定契约）

```text
reference_missing              reference_not_selected
target_not_selected            reference_equals_target
sync_channel_not_found         sync_duplicate_target
sync_sample_rate_mismatch      sync_unsupported_format
sync_insufficient_signal       sync_estimation_failed
```

与既有 reason code **不重复**：`audio_*` 系列属 6.1.x（v0.7.1 已发布），
`sync_*` / `*_not_selected` / `*_missing` 系列属本周期。全部由
`core/audio_sync.py` 以模块常量导出，不使用裸字符串。

---

## 6.3 Phase 4A：音频执行图判定 + 选择性 MP4 音频保留（**不属于 v0.7.1**）

> ⚠️ **版本边界**：v0.7.1 已发布（tag `v0.7.1` = `e613b07`）。本节是 v0.7.1
> **之后**的增量，不是 v0.7.1 的内容。6.1.x 冻结的是已发布行为，6.2 是
> arbitrary-reference，本节是 Phase 4A。

### 6.3.1 解决的问题

v0.7.1 里"走路由还是走混音"这个决定**藏在** `run_audio_render()` 内部，
任何要接入最终容器输出的代码都得把这套判断抄一遍 —— 那等于两套图选择
逻辑，迟早分叉。Phase 4A 把它提出来成为显式概念。

### 6.3.2 `AudioExecutionPath`：唯一的图判定

```text
AudioPlan
    ↓
resolve_audio_execution_path()          core/audio_execution.py
    ↓
NONE / STREAM_COPY / PCM_ROUTE / PCM_MIX
```

| path | 含义 | 谁能执行 |
|---|---|---|
| `NONE` | 无计划 / 无选中声道 | 生产默认 `-map 0` + `-c:a copy`（不经本层） |
| `STREAM_COPY` | 输出恰为若干条**完整源流的自然顺序** | `-map` + `-c:a copy` |
| `PCM_ROUTE` | 输出是源声道的**子集 / 重排** | `core.audio_route`（PCM） |
| `PCM_MIX` | 需要样本级合成 | `core.audio_mix`（PCM） |

**判定只有一份实现**：混音意图用 `core.audio_execution.mix_intent_bus()`
（`audio_process.py` 直接 import 它，私有副本已删除）；结构校验复用
`validate_render_plan()`。优先级（显式 bus → `plan.mix_buses` →
`plan.mix_mode`）与抽离前逐条一致，并由回归钉住"显式判定 == 真实渲染"。

`STREAM_COPY` 的判据比 `AudioMapSpec.strategy` **更严格**：`-map` 的位置
语义是"每个 `-map` 参数按顺序占用输出流编号"，而 `-map <in>:a:<pos>` 必然
带出该流的**全部**声道且顺序固定。因此只有"每条流各自完整、连续、自然
顺序"才可 copy；`k` 条 mono 流互换顺序**仍是** copy（每条流各自完整）。
"单条 4CH 流取第 2 声道"不是 copy —— 必须走 PCM。

### 6.3.3 选择性保留：`AudioRetentionSpec`

```text
AudioPlan (+ AudioTimeline)
    ↓
build_audio_retention()                 core/audio_retention.py
    ↓
AudioRetentionSpec
    ├─ default_plan=True   -> arguments() == []      (默认路径: 什么都不做)
    ├─ no_audio=True       -> ["-an"]
    ├─ 全部 COPY           -> ["-map", sel, …, "-c:a", "copy"]
    └─ 需要 PCM            -> arguments() 抛异常      (Phase 4B)
```

* 选择器一律 `"<input>:a:<audio_position>"`。**输入前缀必须显式写出**：
  `-map a:0` 在 ffmpeg 里不是"第一个输入的第 0 条音频"，缺输入前缀时会
  按流索引解释。`input_index` 为 `None` 明确落成 `0`，绝不省略。
* **顺序权威是 `AudioTimeline.output_channel_ids`**：与本层从
  `AudioMapSpec` 推出的顺序不一致即 `audio_retention_order_mismatch`
  并拒绝执行 —— 不允许出现两个顺序真相。
* COPY 单元必须构成输出的**前缀**，否则纯 `-map` 拼接会给出错误音轨顺序
  （`audio_retention_channel_filter_unsupported`）。
* `MIXING` 是**转交信号**，不是"计划非法"：`executable=False`、无 `-map`、
  交回 PCM 图。

### 6.3.4 与视频完全解耦

音频的选择与保留是**独立决定**：`core/audio_execution.py` /
`core/audio_retention.py` 不 import `encoders/` / `preservation/` /
`core.batch_hw`，API 中没有 `profile` / `crf` / `pix_fmt` 等视频参数，也不
构造任何 `-c:v`。回归以**结构性**方式断言这一点（AST 检查 import 集合与
公开参数名），而不是靠字符串扫描文档。

`-c:v copy` 只出现在测试里，作用是给输出容器一个视频上下文（证明音频决定
不受视频处理影响），**不是**本层的行为。

### 6.3.5 默认路径不变

```text
AudioPlan = None  ->  AudioRetentionSpec.default_plan == True
                  ->  arguments() == []
                  ->  既有 `-map 0` + `-c:a copy` 原样保留
```

"不变"是靠**什么都不做**保证的：本层不重拼默认 argv，`build_audio_retention
(None)` 返回空参数。默认规格的 `stream_copyable` 为 False（没有输出单元），
避免被误当成"选择性保留成功了"。

### 6.3.6 明确边界（Phase 4A **不**做）

```text
音频编码 (AAC / Opus / …)           PCM 写回编码音轨
声道过滤 filtergraph                码率 / 质量参数
MP4 mux 的完整实现                  新 CLI (仍为库级能力)
drift correction / resampling
```

### 6.3.7 本阶段新增的 reason codes（稳定契约）

```text
audio_retention_source_missing                   (core/audio_retention)
audio_retention_selector_unknown
audio_retention_order_mismatch
audio_retention_channel_filter_unsupported
audio_retention_execution_invalid
```

`core/audio_execution.py` 不新增 reason code: 它的 `issues` 直接携带
`validate_render_plan()` / `validate_mix_bus()` 的既有稳定 reason
(避免同一件事有两个名字)。

---

## 6.4 Phase 4B：音频编码 + 最终输出编排（**不属于 v0.7.1**）

> ⚠️ **版本边界**：v0.7.1 已发布（tag `v0.7.1` = `e613b07`）。本节是 v0.7.1
> **之后**的增量。6.1.x 冻结已发布行为，6.2 是 arbitrary-reference，6.3 是
> Phase 4A，本节是 Phase 4B。

### 6.4.1 本阶段唯一新增的能力

```text
PCM  ->  audio encoder  ->  encoded audio  ->  final output composition
```

这是第一次允许"PCM 变成编码音轨并进入最终容器"。**视频编码没有被碰**：
视频产物由调用方给出, Composer 只做 stream copy。

### 6.4.2 四层边界（硬性架构约束）

```text
┌──────────────────────┐                ┌──────────────────────┐
│ Audio Domain         │                │ Video Domain         │
│ core/audio_encode.py │                │ encoders/            │
│ core/audio_*.py      │                │ production/encode.py │
│                      │                │ preservation/        │
│ AudioPlan            │                │ core/batch_hw.py     │
│ AudioPlan            │                │ 解码 / 编码 / copy    │
│ execution path       │                │ 分辨率 / fps / pixfmt │
│ timeline / route/mix │                │                      │
│ encode               │                │                      │
└──────────┬───────────┘                └──────────┬───────────┘
           │ EncodedAudioOutput                    │ VideoOutputArtifact
           ▼                                       ▼
      ┌─────────────────────────────────────────────────┐
      │ OutputComposer        core/output_compose.py    │
      │ (不属于任何一方; 只认识两个**契约**)              │
      │ stream mapping / ordering / container / metadata │
      └─────────────────────────────────────────────────┘
                             ↓
                        final container
```

依赖**严格单向**: `Composer -> {AudioOutput, VideoOutput} -> ffmpeg`。
反向一律禁止, 并由回归以 AST 断言钉住 (§6.4.6)。

### 6.4.3 Audio Domain：`core/audio_encode.py`

职责**很窄**: 只做 `PCM -> encoded audio`。

| 它可以 | 它不可以 |
|---|---|
| 消费已渲染的 PCM (WAV) | 读 `AudioPlan` 决定路由/混音 |
| 产出 `EncodedAudioOutput` | 决定输出顺序 (那是 `AudioTimeline`) |
| 校验采样率/声道数与 timeline 一致 | 发明 duration |
| 调用 ffmpeg 做编码 | 找 sync reference / 算 offset |
| | 碰视频的任何东西 |
| | 决定容器怎么排布音轨 |

**不重新实现渲染**: PCM 复用既有 `core.audio_process.run_audio_render()`
(它已经实现"同一张图只换节点"), 因此:

```text
AudioPlan
   ↓ run_audio_render()            (既有; routing / mixing / timeline)
AudioTimeline + rendered WAV
   ↓ encode_audio()                (本模块; 只编码)
EncodedAudioOutput
```

临时中间 WAV 的生命周期在本层收口: 默认 `finally` 清理, **异常路径也不留
工作区垃圾**; `keep_intermediate=True` 才保留 (调试/回归)。

**采样率与声道布局不偷偷改**: 采样率与声道数必须来自 `AudioTimeline`,
不一致直接拒绝 (`audio_encode_sample_rate_mismatch`) —— **不 resample**。
Ffmpeg 命令里**不传** `-ar` / `-ac` / `-channel_layout`: 中间 WAV 是自描述
的 (`WAVE_FORMAT_EXTENSIBLE` + channel mask), 布局因此来自最终 PCM 输出,
而不是"把输入布局复制到输出"(routing / mixing 之后输入布局可能已经不代表
输出了)。

格式表是**显式**的 (AAC / PCM / FLAC), 不是 codec framework: 没有能力探测、
没有 fallback 链、没有 bitrate/quality/preset/loudness 参数。

### 6.4.4 Output Contract

两个域各自产出**同一个最小形状**: 一个已经落盘的文件 + 它的容器身份。

| 产物 | 表达 | 含义 |
|---|---|---|
| `EncodedAudioOutput` | `path` + `codec` + `sample_rate` + `channel_count` + `expected_frames` + `channel_ids` | 音频域交付的编码音轨 |
| `VideoOutputArtifact` | `path` + `container` (+ `stream`) | 视频域交付的已编码/已复制视频 |

契约里**没有**编码参数: 怎么编码是各自域的事, Composer 不参与决定。

`EncodedAudioOutput.expected_frames` 来自 `AudioTimeline` (**权威**),
`probed_frames` 是 ffprobe 读回的实测值。有损格式 (AAC) 的编码器
priming/padding 会造成少量帧差 —— 该差异被**记录**为 warning 而不是被忽略,
`timeline` 始终是时长权威。

### 6.4.5 Composer：`core/output_compose.py`

只负责容器层面的四件事: **stream mapping / stream ordering / container
output / metadata policy**。

```text
-input video.mp4           # VideoOutputArtifact
-input encoded.aac [...]   # EncodedAudioOutput, 顺序 = 容器里的音轨顺序
-map 0:v:0 -c:v copy       # 视频一律 stream copy, 无任何视频编码参数
-map 1:a:0 -c:a copy ...   # 音频一律 stream copy, 顺序 = 传入顺序
```

* 音频**顺序权威是传入顺序**, 也就是 `AudioTimeline.output_channel_ids` 在
  编码产物上的体现 (`EncodedAudioOutput.channel_ids` 原样携带) —— Composer
  不重新判断顺序;
* Composer **不**判断 PCM_ROUTE / PCM_MIX: 那是
  `core.audio_execution.resolve_audio_execution_path()` 的唯一权威;
* Composer **不**找 sync reference、**不**算 offset;
* Composer **不**截断 / **不**循环音频: 命令里没有 `-shortest`, 音频比视频
  长时容器取二者较长 (容器不擅自决定内容长度);
* 已知边界: 只映射**主**视频流。次视频流 (DJI 附加封面图等) 属于视频域的
  容器策略 (`preservation/` 的 MP4Box 重建路径), 本层不替它猜。

### 6.4.6 解耦如何被**强制**（不是靠人工 review）

回归里有一条架构断言, 每次 `--level unit` 都会跑:

```text
Audio -> Video   音频模块 import {encoders, preservation, batch_hw, …} == 0
Video -> Audio   视频模块 import {core.audio_encode, core.audio_execution,
                  core.audio_retention, core.audio_process, core.audio_timeline,
                  core.audio_mix, core.audio_pcm, …} == 0
Composer         import 任何音频算法模块 == 0 (只允许契约 + ffmpeg)
Audio API        公开参数名里出现 {profile, crf, preset, pix_fmt, fps} == 0
```

⚠️ 两点精确性要求 (否则断言会给出误导性的"违规"):

1. 按**精确模块路径**匹配, 不用 tail 匹配 —— `preservation/audio_sync.py`
   是既有的 GPAC 重封装 helper (v0.7.1 起被经典路径生产调用), 与
   `core.audio_sync` **没有任何关系**;
2. 禁止集只包含**音频域模块** (`core.audio_*`)。既有模块 (
   `preservation/audio_sync` 等) 不在其列: 本阶段不重构它们, 因此也不该由
   本阶段的断言要求它们改变。

### 6.4.7 明确边界（Phase 4B **不**做）

```text
drift correction                resampling
loudness / LUFS / AGC / limiter / compressor / EQ
多 codec 策略框架 / bitrate 框架 / quality preset 框架
新 CLI (仍为库级能力; 默认生产路径不增加开关)
次视频流的容器策略 (交给 preservation/)
Phase 5 的任何内容
```

默认路径**完全不变**: `AudioPlan = None` -> `AudioExecutionPath.NONE` ->
生产默认音频路径不动; 不会因为新增 audio encoder 就自动重编码音频。

### 6.4.8 本阶段新增的 reason codes（稳定契约）

```text
audio_encode_format_unsupported           (core/audio_encode)
audio_encode_render_failed
audio_encode_failed
audio_encode_no_output
audio_encode_sample_rate_mismatch
audio_encode_verify_failed

output_compose_no_video                   (core/output_compose)
output_compose_audio_missing
output_compose_failed
output_compose_verify_failed
```

---

## 6.5 Phase 4C：音频输出接入生产入口（**不属于 v0.7.1**）

> ⚠️ **版本边界**：v0.7.1 已发布（tag `v0.7.1` = `e613b07`）。本节是 v0.7.1
> **之后**的增量。6.1.x 冻结已发布行为，6.2 arbitrary-reference，6.3 Phase 4A，
> 6.4 Phase 4B，本节是 Phase 4C。

### 6.5.1 解决的问题

Phase 4A/4B 交付了完整音频输出能力, 但生产入口 `1kt.py` **完全触达不到**
它们 —— `core.audio_*` 在生产代码里零调用者, 能力停在库级。Phase 4C 把它
接进真实生产管线, 同时**不破坏默认路径**。

### 6.5.2 生产图（音频与视频是平行分支）

```text
CLI / config
      │
      ├────────────────────┐
      ▼                    ▼
Video Pipeline        Audio Planning
(既有编码路径)         (--audio-plan)
      │                    │
      │               AudioExecutionPath
      │                 ├─ NONE        -> 什么都不做
      │                 ├─ STREAM_COPY -> 委托既有 retained stream copy 路径
      │                 └─ PCM_ROUTE/MIX
      │                        ↓
      │                   Audio Encoding
      │                        ↓
      │                 EncodedAudioOutput
      ▼                    │
VideoOutputArtifact  ──────┘
      │
      ▼
  OutputComposer
      ↓
  final container
```

**不是** `Video Pipeline -> Audio Pipeline`: 视频照既有路径编码成独立产物,
音频独立决定, 两者只在 Composer 汇合。

### 6.5.3 三层职责

| 层 | 位置 | 只做什么 |
|---|---|---|
| 跨域编排 | `production/output.py` | 执行图分流、调用既有音频 API、调用 Composer |
| 输入适配 | `core/audio_request.py` | `--audio-plan` JSON -> **既有** `AudioPlan` |
| 容器编排 | `core/output_compose.py` | stream mapping / ordering / container / metadata |

`production/output.py` **不认识** `AudioMixer` / `AudioPCMReader` /
`ChannelTimeline`; 它只调用公开 API (`core.audio_probe` 出计划、
`core.audio_execution` 判定、`core.audio_encode` 编码、
`core.audio_retention` 出整流规格、`core.output_compose` 组装)。

### 6.5.4 执行图仍然是唯一权威

编排层**不写**任何 `if mix / if route / if copy`。分流完全由
`resolve_audio_execution_path()` 的结果决定:

```text
NONE         -> 立即返回 applied=False, 一个字节都不碰
STREAM_COPY  -> build_audio_retention() 的选择器 (相对源文件的 0:a:N)
PCM_ROUTE    -> encode_audio_from_plan() (内部复用 run_audio_render)
PCM_MIX      -> 同上 + mix_bus
```

`NONE` 的语义是"什么都不做", 而不是"重新拼一遍默认 argv" —— 生产默认路径
因此**结构上**不可能被改变。

### 6.5.5 视频产物与"视频专用命令派生"

Phase 4B 的 Composer 需要"一个已经落盘的视频产物"。生产软件路径
(`encoders/x265.py` / `svtav1.py`) 的命令是 `-map 0` + `-c:a copy` 一次成型,
因此显式音频计划下必须先把视频独立出来。做法是**派生**: 从同一条命令里只
去掉音频相关 token (`-map 0`、`-c:a/-c:s/-c:d/-c:t` 及其取值) 并补 `-an`,
**不重写任何编码参数**。回归用视频基本流 sha256 钉住"视频没变"。

⚠️ 派生刻意是**区间式**的: 只处理"全流映射"形态; 若命令形态超出范围, 抛错
而不是产出一条可能同时编了音频的命令。

### 6.5.6 整流保留的输入序号

`AudioRetentionSpec` 的选择器是相对**源文件**的 (`0:a:N`), 而 Composer 的
第 0 个输入是视频产物。因此编排层把源文件作为**额外输入**给出, 并用
`selector_map={"0": "1"}` 把选择器前缀重映射到实际输入序号。本层只重映射
前缀, 不解释流语义。

### 6.5.7 CLI 暴露

只新增**一个**参数:

```text
--audio-plan <json 文件>        (默认不启用)
```

* 默认(不指定) = 既有 `-map 0` + `-c:a copy`, 完全不变;
* 计划文件用既有声道身份 `"<source>:s<stream>:c<channel>"` 表达 select /
  exclude / map, 可选 `encode.format` (aac / pcm / flac);
* 选择为空 -> 计划被判为默认计划 -> 执行图 `NONE` -> 等于不启用;
* 未知键 / 未知版本 / 未知 format / map 与 select 集合不一致 -> **明确报错**
  (绝不静默忽略用户显式给出的计划);
* 仅经典软件路径 (x265 / svtav1) 支持; 硬件后端与 Sony/DJI 保留管线
  **明确报错**(`rc=2`), 不静默忽略;
* `--audio-plan` 与 `--channel-sync` 同时给出 -> 明确报错(两者都决定最终
  音频)。

CLI **不暴露**内部实现: 参数里没有 `PCM_ROUTE` / `PCM_MIX` /
`AudioTimeline` / `AudioExecutionPath` / `AudioRetentionSpec` 这些词。

`production/encode.py`（原 `1kt.py`）**不 import 任何 `core.audio_*`**:
计划解析、编排与组装全部收在
`production/output.py` 之后 (架构断言钉住, 含函数内 import)。

### 6.5.8 本阶段新增的 reason codes（稳定契约）

```text
audio_request_missing                     (core/audio_request)
audio_request_parse
audio_request_version
audio_request_invalid
audio_request_selection

production_audio_plan_invalid             (production/output)
production_audio_retain_invalid
production_audio_selector_mismatch
production_verify_failed
```

### 6.5.9 明确边界（Phase 4C **不**做）

```text
drift correction / resampling / loudness / LUFS / AGC / limiter / compressor
自动多文件同步
多 codec 能力框架 / bitrate 框架 / quality preset 框架
次视频流的容器策略 (交给 preservation/)
硬件后端与 Sony/DJI 保留管线上的音频计划 (明确报错, 未实现)
Phase 5 的任何内容
```

---

## 6.6 Phase 5：格式感知 + 外挂音频 + 0.8.0 发布（**v0.8.0 的内容**）

> ⚠️ **版本边界**：v0.7.1 已发布（tag `v0.7.1` = `e613b07`）。6.2–6.6 都是
> v0.7.1 **之后**的增量；6.6 是随 tag `v0.8.0` 一起发布的最后一块。
> 6.1.x 冻结的是已发布行为，本节是**已发布**的新能力。

### 6.6.1 解决的问题

Phase 4C 之后音频已经能进生产输出，但三件事仍然靠"人肉约定"：

```text
1. 输入是 PCM 还是 compressed?   -> 没人显式判定, 对齐/编码全靠调用方自觉
2. 输出该用什么 codec / 码率?     -> AudioFormatSpec 默认 AAC, PCM 输入也会被
                                     悄悄转成 AAC (§6 明确禁止)
3. 摄影机旁边的独立录音文件?      -> 必须手工写进计划文件, 没有发现规则
```

Phase 5 把这三件事变成**确定性规则 + 可测试的模块**。

### 6.6.2 三个新模块（都在音频域内）

```text
core/audio_format.py            输入格式分类 + alignment 策略 + 输出编码决议
core/audio_external.py          外挂音频发现 (文件名规则) + 并入既有 AudioSource
core/audio_output_structure.py  有效映射 -> 输出流结构 (输出几条流, 各含哪些声道)
```

依赖方向仍然是单向的：它们只读 `AudioPlan` / `AudioStream` / `effective_mapping()`
与既有的 `output_tracks()`，**不**读 PCM、**不**拼 argv、**不**起进程，
也**不**认识 `encoders/` / `preservation/`（由回归的 AST 断言钉住）。

### 6.6.3 输入格式分类（§3）

判据只有一条：**ffprobe 的 `codec_name`**。

```text
pcm_* (含 pcm_s16le / pcm_s24le / pcm_s32le / pcm_f32le / pcm_f64le …) -> PCM
其它一切 audio codec (aac / opus / flac / mp3 / vorbis / ac3 …)          -> COMPRESSED
未知 / 缺失 codec                                                        -> COMPRESSED (保守)
```

没有第二套 codec probe：外挂文件走的是 `core.probe.probe_streams()`，与
`probe_source()` **共用同一个 `-show_entries` 常量**，因此外挂来源的 raw
stream 形状与容器来源逐字段一致（唯一的区别是前者允许没有视频流）。

### 6.6.4 alignment 策略（§4/§5/§40/§41）

`resolve_alignment(plan, requested)` 是纯函数，判定表是穷举的：

| requested | 参与来源格式 | enabled | reason |
|---|---|---|---|
| `disabled` | 任意 | False | `alignment_disabled_by_request` |
| `enabled` | 全 PCM | True | `alignment_enabled_pcm` |
| `enabled` | 含 compressed (含混合) | True + **warning** | `alignment_enabled_compressed` |
| `auto` | 全 PCM | True | `alignment_default_pcm` |
| `auto` | 含 compressed | False | `alignment_default_compressed` / `_mixed` |

要点：

* **`enabled` 不等于"自动猜 reference"**。reference 仍然只能由
  `SyncPlan.reference_channel_id` 显式给出；没有 reference 时 alignment 只是
  "允许进入图", 不产生任何 offset（`AudioPlan` 里也不写任何东西）。
* compressed 被显式要求 alignment 时给出 §5 的 warning 原文，并走
  **decode → PCM → align → 重编码**。禁止的做法是"在压缩包上伪造时间戳平移"
  —— 那不是样本级对齐，实测 AAC 解码本身就有 1024 样本的编码器 priming，
  伪造时间戳会留下整整 1024 样本的误差。
* 混合 (PCM + compressed) 在 `auto` 下 **DISABLED**：compressed 一侧有否决权，
  因为启用它就意味着必须解码重编码，而默认路径不做这件事。

### 6.6.5 输出编码的优先级链（§6–§10/§35）

```text
manual override  >  source-derived defaults  >  encoder default
```

* "manual" 与"没写"必须分得开，因此请求解析时记录
  `ExplicitFormat`（用户真的拧过哪些旋钮）；`AudioFormatSpec` 的默认值仍是
  AAC，但它现在只表示 encoder default，不再代表"用户要 AAC"。
* **PCM 输入默认输出 PCM**（§6），**compressed 保持 source codec + source
  bitrate**（§7/§35），`pcm_*` → PCM、`aac` → AAC、`opus` → Opus、`flac` → FLAC；
  表里没有的 codec 退回 encoder default 并记 `audio_format_inherit_unavailable`
  warning（不静默转码）。
* codec 继承是**按输出流**做的：一条 AAC 外挂录音与一条 PCM 源在同一份输出里
  可以各自保持自己的 codec。
* **lossless 输出不允许 bitrate**（§10）：PCM/FLAC 带 `-b:a` 一律
  `audio_format_bitrate_not_applicable`，不是静默忽略。
* 采样率永远来自 `AudioTimeline`；这里只做一致性校验，**不偷偷 resample**。

### 6.6.6 外挂音频的发现规则（§17–§22/§30–§33）

```text
audio filename stem 必须以 video stem 精确开头 (case-insensitive)
且 video stem 之后的第一个字符必须是: 结束 / "-" / "_"
只扫描视频所在的**那一个**目录, 只考虑音频扩展名白名单 (不含 .mp4/.mov)
```

排序是完全确定的：

```text
rank 0  主干完全相同 (clip001.wav)
rank 1  纯数字序号, 按**归一化数值** (前导零无关) 再按文件名
rank 2  其它合法后缀 (clip001-rec.wav / clip001_audio.wav)
最终 tie-break = 完整文件名的 case-insensitive lexical order
```

* `_1` / `_01` / `_001` / `_0001` 的序号都归一化为 1，但**仍然是不同候选**；
  归一化后相同的用文件名 lexical order 决定先后 —— 顺序只由文件名决定，
  与文件系统枚举顺序无关。
* **多候选全部纳入**（不是只挑一个）；**没有候选不报错**（§30），视频照常
  用自己音频处理。
* 外挂来源的身份就是**带扩展名的文件名**（`clip001.wav`s 与 `clip001.aac`
  因此不会碰撞），并且它一进来就是普通的 `AudioSource` / `AudioStream` ——
  **没有** `ExternalAudioPlan` / `ExternalAudioTrack` / `ExternalAudioChannel`
  之类的第二套模型。

### 6.6.7 输出流结构（§22–§27/§36–§38）

`core.audio_output_structure.build_output_structure()` 把有效映射切成若干条
**输出音频流**：

```text
主来源声道   -> 按**既有输出单元**切分 (相邻且同一条源流 = 一条输出流)
外挂来源声道 -> 按结构策略切分
```

策略 (manual > input source mapping > default project mapping)：

```text
SOURCE (默认)  跟随每个输入来源自身的流结构   (§22/§23)
INDEPENDENT    一个声道 = 一条输出流          (§26 / Case A / Case D)
GROUPED(n)     连续 n 个声道 = 一条输出流, 跨文件继续成组 (§24)
```

* **主来源的输出结构不被本模块改变**（§12/§13）——这是"mapping 默认保持"的
  结构性保证，而不是靠约定。
* 不变量：`Σ len(group) == len(effective_mapping)`；做不到就报
  `audio_grouping_channel_lost`，绝不"部分成功然后偷偷丢声道"（§38）。
* 奇数剩余保留（§37）：3CH + 2CH grouped → `2CH + 1CH`，既不丢弃也不复制。
* 每条输出流各自决定执行手段：整条完整源流用 `-map` + copy（不解码不重编码），
  其余渲染 + 编码一次；**两者可以在同一次输出里混用**，输入序号由编排层显式
  分配并在 compose 后逐条核对。

### 6.6.8 alignment 与输出结构的关系（本阶段最重要的一条）

一旦真的产生了**非零 offset**，整份输出必须共用**同一份 render window**：

```text
-map + stream copy  = 把源字节原样搬进容器, 没有"时间原点"可言
带 offset 的声道    = 按统一 timeline 重新取样, window 起点可能不是 0
                      (一条 target 前移 480 样本 -> union window 从 -480 开始)
```

两者混在同一个容器里就是两条流各有各的原点，表现出来恰好是"对齐没生效"。
因此 `production/output.py` 在检测到非零 offset 时会：

1. 放弃 stream copy（保留的字节无法表达这个 window）；
2. 由 `core.audio_encode.shared_render_window()` 向时长权威
   (`AudioTimeline`) 要**一份** window，所有输出流共用它渲染；
3. **组数与每组声道保持不变** —— mapping 不因为 alignment 而改变（§13/§14）。

同理，`core.audio_execution._stream_copyable()` 现在把"该声道带非零已应用
offset"也算作**不可 copy**：`-map` 表达不了样本级平移。

### 6.6.9 AAC 的容器从 ADTS 改为 MP4 家族（正确性修正）

`AudioEncodeFormat.AAC` 的容器由 `adts` 改为 `mp4`（后缀 `.m4a`）。原因不是
偏好而是实测：

```text
PCM -> AAC(ADTS) -> 解码    实测内容整体后移 1024 样本 (编码器 priming, ADTS 无法携带)
PCM -> AAC(MP4)  -> 解码    实测内容位置与输入一致 (priming 写进 edit list)
PCM -> Opus(Ogg) -> 解码    实测一致 (pre-skip)
```

alignment 是样本级操作，若重编码这一步自己就把内容挪 1024 样本，那"重编码
对齐"就没有意义。同时 `_probe_audio()` 不再把 `nb_frames` 当样本数：MP4 家族
的音频流报的是 **packet 数**（AAC 一包 1024 样本），因此现在以
`duration × sample_rate` 为权威样本数，`nb_frames` 只在 duration 不可得时兜底，
并在两者口径不同时标注 `frames_source`。

### 6.6.10 请求 schema 的加法式扩展（version 仍为 1）

```json
{
  "version": 1,
  "encode":    { "format": "opus", "bitrate": "96k" },
  "channels":  { "select": [...], "exclude": [...], "map": [...] },
  "alignment": "auto" | "enabled" | "disabled",
  "sync":      { "reference": "<channel_id>" },
  "mapping":   { "mode": "source" | "independent" | "grouped", "group_size": 2 },
  "external":  {},
  "note":      "…"
}
```

`alignment` / `sync` / `mapping` / `external` 是**可选**键：旧文件语义完全不变，
因此版本号仍是 1（版本号守的是不兼容变更）。未知键依然一律拒绝。CLI 没有新增
参数 —— `--audio-plan` 仍是唯一的音频入口。

### 6.6.11 本阶段新增的 reason / warning 契约

```text
audio_alignment_no_channels             参与输出的来源为空, 无 offsets 可算
audio_format_bitrate_not_applicable     lossless 输出被指定了 bitrate (§10)
audio_format_inherit_unavailable        (warning) 输入 codec 无可继承编码器
audio_mapping_policy_invalid            mapping 策略非法 (未知 mode / group_size)
audio_grouping_channel_lost             输出结构没有覆盖全部映射声道 (§38)
external_video_stem_empty               无法从视频名推出主干
external_directory_missing / _unreadable
external_probe_failed                   匹配到的外挂文件读不出来 (明确失败)
production_alignment_failed             alignment 估计/校验失败
production_group_input_unknown          某条输出流找不到输入文件
```

### 6.6.12 明确边界（Phase 5 **不**做）

```text
drift correction / resampling / loudness / LUFS / AGC / limiter / compressor
自动多文件同步 (外挂音频只按文件名规则发现, 不做内容匹配)
quality / preset / VBR 策略框架, codec 能力数据库
多 mixer sink 的输出结构 (混音图仍然只产出一条流)
硬件后端与 Sony/DJI 保留管线上的音频计划 (仍然明确报错)
P5
```

---

## 6.7 硬件后端接入 `--audio-plan`（**post-v0.8.0**）

> **版本边界**：v0.8.0 已发布（tag `v0.8.0` = `3b4cf17`）。本节是 v0.8.0
> **之后**的增量：`--audio-plan` 从"仅经典软件路径"扩展到 NVENC / QSV。
> 版本号与 tag **未改动**, 发布另行决定。

### 6.7.1 目标与结论

```text
x265    + --audio-plan   PASS（4C 起）
svtav1  + --audio-plan   PASS（4C 起）
nvenc   + --audio-plan   PASS（本节）
qsv     + --audio-plan   PASS（本节）
qsv-av1 + --audio-plan   PASS（本节）
nvenc-av1 + --audio-plan 本机无法创建 AV1 编码器（既有限制, 与音频无关, 见 §6.7.7）
Sony / DJI + --audio-plan 仍然不支持: 逐文件明确拒绝（不扩大范围）
```

原则: **视频后端能产出一个独立的视频产物, 就应该能与音频产物组合**。

### 6.7.2 架构: 一条单向的"接手"契约

硬件批量层 (`core/batch_hw.py`) 与音频域之间**没有**任何直接依赖。两侧唯一的
接缝是一个视频侧定义的、**不含音频词汇**的回调契约:

```text
@dataclass(frozen=True)
class VideoHandoff:            # 视频侧定义
    source: Path               # 原始输入
    video: Path                # 本层刚产出的**视频产物**
    output: Path               # 期望的最终文件
    work_dir: Path
    file_logger: Any = None    # per-file 日志句柄

@dataclass
class HandoffOutcome:          # 接手方回填
    ok: bool; applied: bool; detail: str; errors: list[str]

VideoHandoffHook = Callable[[VideoHandoff], HandoffOutcome]
```

`encode_one_hw_classic(..., video_handoff=None)`:

* **未注册**（默认）→ 行为与以前**逐字相同** (`--audio-copy`, 一趟 video+audio);
* **已注册** → `audio_copy=False` (只产出视频), 编码成功后**不改名到 `dst`**,
  而是把 `VideoHandoff` 交给接手方:
  * `applied=True` → 最终文件已写好, 删掉中间产物, 照常 postprobe;
  * `applied=False` → 接手方判定"无事可做"(空计划), 中间产物**原样**改名成
    `dst` —— 退化为既有行为, 而不是另拼一条命令;
  * `ok=False` → **明确失败** (计划被拒绝时绝不忽略计划继续输出)。

接手的实现在 `production/encode.py` (`_audio_plan_handoff`), 它调用
`production.output`。
因此依赖方向仍然是:

```text
production orchestration (production/encode.py -> production.output)
        |
        +-- Video Encode Backend (NVENC / QSV / x265 / SVT-AV1)  —— 不认识音频
        +-- Audio Backend      (AudioPlan -> AudioOutput)        —— 不认识视频后端
        +-- Output Composer    (两者 -> 最终容器)
```

**为什么用回调而不是让 `batch_hw` 直接调音频**: 后者会把硬件批量层变成音频域的
调用方, 硬解/硬编路径就会被音频计划的存在牵动。回调把方向反过来 —— 视频侧只
提供"我产出好了", 谁来接手、做什么, 由生产编排层决定。回归用 AST 断言长期钉住:
`core/batch_hw.py` 与 `encoders/*` 里 `core.audio_*` import = 0, 且**代码层面**
不出现音频域内部类型名。

### 6.7.3 一个实现, 两种后端

软件路径与硬件接手方调用**同一个** `_apply_audio_plan()`
（`production/encode.py`）, 它内部
只通过 `production.output` 触达音频域。这不是为了省代码, 而是 §26 的要求:

> 同一个 `AudioPlan` 换视频后端, 音频结果必须一致。

两条路径各写一遍是唯一能破坏这个性质的方式。回归断言:
`production/encode.py` 里 `produce_audio_output` 只有**一个**调用点; 同一个计划在
x265 / svtav1 / nvenc / qsv 上产出的音频结构签名 (codec, 声道数, 采样率, 顺序)
完全相同。

### 6.7.4 执行顺序

```text
hardware decode (--hw-decode 决定, 与音频计划无关)
    -> NVENC / QSV video encode  (audio_copy=False)
    -> video artifact (.part.mov, 纯视频 MP4)
         |
AudioPlan -> Audio Backend -> audio artifact(s)
         |
    OutputComposer -> final MP4 -> os.replace 到 dst
```

`--check full` 的 PSNR/SSIM 质量门在视频产物上照常执行, **先过门再接手**;
`--channel-sync` 与 `--audio-plan` 在 CLI 层互斥, 因此接手路径里不存在第二条
改音频的路径。

### 6.7.5 视频完整性

硬件编码器在同一素材上是确定性的 (本机实测 NVENC / QSV 连跑两次视频基本流
sha256 相同), 因此这里可以用最强判据:

```text
同一素材, 默认路径 vs --audio-plan -> 视频基本流 sha256 **完全相同**
```

实测 (FAST 档, 320x240, 同一个 4CH 素材):

```text
nvenc  e09fe9d62eb8c9d1…  默认 / +PCM / +AAC / +外挂 / +对齐   全部一致
qsv    dc4ff4b78669986d…  默认 / +PCM / +AAC                    全部一致
硬件解码下 (--hw-decode auto):
nvenc  108d493d9d5a5580…  默认 / +计划                           全部一致
qsv    02b37a852f440471…  默认 / +计划                           全部一致
```

同时逐案断言 `codec / width / height / fps` 不变。

### 6.7.6 硬件解码不受影响

`--hw-decode auto` 的路由 (`encoders/hwdecode.route_decode`) 完全不受音频计划影响。
实测 (HEVC 4:2:0 10-bit 素材, 白名单组合):

```text
[HWDEC] decode route: backend=nvenc codec=hevc 4:2:0/10bit policy=auto
        -> HARDWARE (reader=avhw, reason=proven_combination)
```

加载了带 `--audio-plan` 的运行后日志里**仍然是 HARDWARE**, 并且视频基本流与
"硬件解码 + 无计划"逐字节一致。即: **AudioPlan 不会把硬件解码踢回软解**。

### 6.7.7 已知限制与实测证据

```text
nvenc-av1 : 编码器无法创建 —— NVEncC raw log:
            "Max bitrate is lowered 80000 -> 66666 due to level 6.1 restriction."
            "nvenc : Error on nvEncInitializeEncoder: 8 (Invalid Level.)"
            "Failed to create encoder"
            触发条件是 configs/nvenc_av1.json 的 level=6.1 与本机 NVENC AV1 编码器不兼容,
            **加不加 --audio-plan 结果完全相同** —— 属于既有的 AV1 profile/驱动
            限制, 本阶段不修改 AV1 架构 (回归同时断言"有计划"与"无计划"都失败)。
qsv-av1   : 正常 (av1 视频 + 计划音频真实产出)。
Sony/DJI  : 不支持 (见下)。
```

### 6.7.8 Sony / DJI: 逐文件明确拒绝

保留管线的音频处理方式与音频域不同, 本阶段**不**重构它们。带计划遇到这类素材时:

```text
ERROR | [AUDIO-FAIL] <src> | the explicit audio plan is not implemented on the
        Sony preservation path; run this file without --audio-plan or use the
        classic software path
-> 该文件 failed, 记入 failed_files.json, 不产出任何文件
```

规则被抽成 `core.batch_hw.audio_plan_refusal(streams, handoff)`, 因此可以用
**真实 Sony 素材**直接断言 (识别为 Sony + 有接手方 → 拒绝; 无接手方 → 不拒绝)。
"没有计划时毫无变化"因此也是被断言的事实, 而不是承诺。

### 6.7.9 用户文档

`docs/audio_plan.md` —— 面向使用者的正式文档 (是什么 / 默认行为 / 各后端支持 /
可运行 JSON 示例 / 选择与排序 / 编码继承与"何时不会重编码" / alignment /
mapping / 外挂音频命名规则 / 硬件用法 / 限制 / 排错)。

回归额外保证**文档不会腐烂**: `docs/audio_plan.md` 里每个 ```json 代码块都必须
能被**真实**请求解析器 (`core.audio_request.parse_audio_request`) 解析通过。
这条断言在写作过程中真的抓到了两个文档缺陷 (一个带 `...` 占位的伪 JSON、一个
`map` 与 `select` 集合不一致的示例), 因此它是有价值的检查而不是形式主义。

---

## 6.8 时变延迟修正的生产路径（P4，**默认 OFF · 未接线**）

> 本节只记录 P4 新增的内容。**它不改变上面任何一节的语义**，也不改变任何默认行为：
> `core/audio_sync_tv.py` 不被任何生产模块 import（有测试断言）。

### 6.8.1 P1 是固定的标量，P4 是逐窗的计划

| | P1（已发布） | P4（本模块） |
|---|---|---|
| 修正量 | **一个标量** `delay_samples` | 每窗一个整数 `shifts[w]` |
| 应用入口 | `core/sync_fix.shift_stream` | `core/audio_sync_tv.apply_shift_plan` |
| 认知状态 | 无（有测量就是有测量） | `TRUSTED` / `UNRESOLVED_GAP` / `REENTRY` |

`shift_stream` 的签名是 `delay_samples: float` —— 整条轨迹在调用前被压成一个数。
**逐窗计划会改变这个签名，因此它不是 drop-in 替换**（`HANDOFF-CHECKLIST.md` §3.4.1）。

### 6.8.2 状态语义：状态是 resolved mask 的纯函数

```text
TRUSTED         本窗自身有被接受的测量
UNRESOLVED_GAP  本窗被拒绝；移位是**策略决定**，不是测量
REENTRY         缺口之后第一个被接受的窗
```

**状态 = f(resolved mask)**，不是 f(块内历史)。禁止 `shifts[-1]`、
previous_chunk、全局可变状态。P3.7 证明逐块状态**不可能**分块不变（一个单窗块
无法知道前面是缺口），从 mask 推导把这个缺陷类整体消除，并让分块不变性自动成立。

`UNRESOLVED_GAP` 是**合法认知状态，不是错误**；错误是另一条线（缺上下文 / mask
非法 / 非有限 / 移位越界 → `AudioSyncError` 子类，一律抛出）。

### 6.8.3 坐标合同：join 是**声明式**的，不是整数除法的隐含结果

```text
out[k] = in[k + S[join(k)]]
join ∈ {latest-start, nearest-centre}        默认 latest-start
sample-domain 与 latest-start 是**同一个函数**，不是第三个候选
```

三个平面必须分开：**窗索引**（名字）、**施加的移位值**（整数）、**输出样本坐标**
（物理修正位置）。P4 实测：两个合同的**索引**一致率 0.21 % / 0.24 %，而**移位值**
一致率 56.94 % / 36.37 % —— 两个不同的问题，互不代替。

与 P1 一致的地方：`shift = +rint(delay)`，`out[n] = in[n+shift]`。

### 6.8.4 策略边界：**产品决定，P4 不替它决定**

| 决定 | 状态 | 归属 |
|---|---|---|
| 缺口策略（hold / no_correction_gap / explicit_state / current） | **DEFERRED** | 产品（D1、D5） |
| 坐标合同（latest-start / nearest-centre） | **DEFERRED** | 产品 + 工程（D2） |
| 残差接受阈值 | **NOT ESTABLISHED** | 产品（D3） |
| 是否启用 | **NOT ENABLED** | 产品（D8） |

`latest-start` 是**实现默认值**，理由是**可复现性**（P3.3–P3.8 的每一个真实素材
数字都是在该合同下产生的，改它会静默改变所有历史 plan），**不是**产品选择。

### 6.8.5 默认 OFF 是**结构性**保证，不是开关

```text
core/audio_sync_tv.py        存在且可 import
但
core/channel_sync.py, core/sync_fix.py, core/sync_estimate.py,
core/audio_plan.py, production/encode.py   都不引用它 —— 由测试断言
```

运行时开关可能被配置或失误打开；**没有任何生产模块 import 的代码不可能运行**。
（`production-semantics.md` §1：这比 feature flag 是更强的默认路径保证。）
一旦产品决定授权启用，`HANDOFF-CHECKLIST.md` §1 第 1 条才变成生效项：那时才需要
flag，并且需要"OFF 路径逐字节一致"的审计。

### 6.8.6 与其它域的隔离（硬性）

```text
不 import encoders / preservation / 硬件后端 / Sony / DJI
不依赖 Video 域，不依赖 AudioPlan（它是声明式的，不执行）
不引入全局可变状态，不引入隐式跨块状态
```

音频域内的新文件，`core/` 内唯一的依赖是 `core/sync_estimate` 的**流式读取面**
（`RawStream`）。

### 6.8.7 实测

| 项 | 值 |
|---|---|
| 复现 P3.11 修正后 PCM | **30/30 条臂逐字节一致**（两条坐标合同、五个策略、六个通道对） |
| 回归套件 | `tests/audio_sync_p4/test_production_sync.py` — **180 例，0 silent-wrong** |
| apply 吞吐 | **671–814 MB/s**，与分块大小无关 |
| apply 内存 | traced 峰值 **9.10 MB 平**；流长 **45×** → 峰值 **1.18×** |
| 状态计数 | 30/30 与 P3.11 的 plan 记录一致 |

详见 `docs/audio-sync-p4/`（`implementation.md` / `validation.md` /
`production-readiness.md` / `P4-FINAL-REPORT.md`）。

---

## 7. 编码后验证：`--check` 三级

| 级别 | Sony | DJI |
|---|---|---|
| `basic`（默认） | 时间线 / 轨清单 / rtmd 载荷 sha256 + 时序 + tref + timecode | 轨道清单 + djmd/dbgi/tmcd 载荷 sha256/size/样本数 + 音频流 + 帧数 |
| `advanced` | 完整结构校验 + Gyroflow | `basic` + Gyroflow 逐帧四元数 |
| `full` | `advanced` + 详细自检（64 项） | `advanced` + 逐轨时基/时长/载荷首尾字节/流级事实 |

`full` 会先探测 Gyroflow 是否安装，未安装则提示并跳过消费端对比
（`preservation/quality.py`、`preservation/selfcheck.py`、`preservation/checker.py`）。

---

## 8. 硬件解码：v0.7.0 起已接入（默认仍为软解）

> **v0.7.0 已于 2026-09-14 并入 `main`**（merge commit
> `merge: integrate v0.7.0 hardware decode into main`），因此本节描述的是
> **当前主线行为**，不再是"调研线未接通"。research/Phase 1 的归档结论仍在
> [`olddocs/docs/hardware-decode/`](../olddocs/docs/hardware-decode/README.md)，
> integration 交付物在 [`docs/hardware-decode/`](../hardware-decode/README.md)。

### 8.1 两条**互相独立**的解码架构

编码器选择与解码器选择是两个独立决策。它们按后端分成两条不同的路径，
**不可互换，也不能互相兜底**：

| 后端 | 解码路径 |
|---|---|
| `x265` / `svtav1` | **FFmpeg 原生硬解**：`-init_hw_device` / `-hwaccel` / `-hwaccel_device` / `-hwaccel_output_format` / `-c:v hevc_cuvid\|hevc_qsv`，随后 `hwdownload` + 像素格式转换，在**同一进程**内交给 `libx265` / `libsvtav1` |
| `nvenc` / `qsv` | **rigaya 自带读端**：`NVEncC64.exe` / `QSVEncC64.exe` 直接打开源文件，读者由**来源类别**决定（Sony → `--avsw`；其余 → `--avhw`） |

**两条路径的 Sony 处置是相反的，而且必须相反。** 这是本节最容易读错的一点：

```text
FFmpeg 路径（x265 / svtav1）
    Sony + 非 Sony      -> 一律优先尝试 FFmpeg 的硬件解码
                            （能力不允许时才回退，回退理由是实测能力理由）

rigaya 原生 reader 路径（nvenc / qsv）
    Sony                -> --avsw，编码前决定，绝不尝试 --avhw
    非 Sony             -> --avhw
    来源未分类           -> --avhw，记录 source_kind=unknown
```

理由不同、层次不同，不能互相推演：

* rigaya 的丢帧是**那个 reader** 在 XAVC open-GOP 时间轴上的行为（实测
  NVEncC 与 QSVEncC 各自 `--avhw` 30 帧只出 27 帧、`rc=0`、文件可播放）。
  **没有**任何测量说 FFmpeg 的 NVDEC/QSV 也会丢帧；把前者的结论外推到后者
  是错误推理，而且会让 Sony 素材无谓地失去硬解。
* 因此 Sony 分类**只作用于 rigaya 原生 reader**。`encoders/hwdecode_ffmpeg.py`
  不导入 `is_sony_source`，`plan_decode()` 也不接收任何来源类别参数——这条
  规则在结构上就传不过去。`HD-B11` 用 AST 断言"该模块的**代码**里不出现
  Sony 标识符"（文档字符串里出现是允许的，它记录的正是这条规则）。

x265/SVT-AV1 侧的执行计划由
`encoders/hwdecode_ffmpeg.py::plan_decode()` 决定并 `apply_decode_plan()`
写入既有 argv；能力探测与实际执行**共用同一份计划结果**，不存在"探测用 A、
执行用 B"。

rigaya 侧的执行路由由 `encoders/hwdecode.py::route_decode()` 决定，它回答
"这个输入、这个后端、这个策略下，**必须**用哪个解码读者，**为什么**"。
判定依据是**来源类别**（`source_kind`），不是 codec 白名单：

| source_kind | 读者 | reason |
|---|---|---|
| `sony`（数据轨带 `rtmd` tag，保留元数据） | `--avsw` | `sony_hardware_decode_safety`——**编码前就决定**，不尝试、不失败、不算回退 |
| `sony` + `--no-metadata` | `--avhw` | 数据轨被丢弃，metadata 完整性不再是交付要求；硬件读端已知丢 leading frames（HEVC 3 / AVC 2），帧数不等只打 WARNING 并保留硬件产物（`sony_no_metadata_hardware_attempt`），以换取硬解效率 |
| `non_sony` | `--avhw` | `proven_combination`（研究线测过）或 `native_hw_integrity_ok`（未测过，由闸门判定） |
| `unknown`（探测为空） | `--avhw`，记录为未分类 | `source_unclassified` |

#### 8.1.1 来源分类契约（以及它的边界）

上面这张表只在"分类可靠"的前提下成立，所以分类本身要写清楚。唯一权威实现是
`core.batch_hw.is_sony_source()`（data 轨 `codec_tag_string == "rtmd"`），
经 `encoders.hwdecode.source_kind_from_streams()` 暴露；项目内**没有**第二套
检测逻辑，也不按文件名、扩展名、分辨率、码率或相机型号猜测
（`tests/selftest/suites/source_contract.py` 有 17 条断言钉住这些性质）。

| 场景 | `source_kind` | 说明 |
|---|---|---|
| A 原始 Sony XAVC，含 `rtmd` | `sony` | 目标场景；真实素材已复核（4:2:0 与 4:2:2 各一） |
| B Sony 经 remux **去掉元数据轨** | **`non_sony`** | ⚠️ **语义缺口**，见下 |
| C probe 未报告 data 轨 | `non_sony` | 与真正的非 Sony 文件在本分类器下**不可区分** |
| D 普通非 Sony 视频（无 `rtmd`） | `non_sony` | 正确；DJI 的 `djmd`/`dbgi` 不会被误判为 Sony |
| E 完全取不到 streams（`[]` / `None`） | `unknown` | 不猜测；**`unknown` 与 `non_sony` 语义不同**，不得互相替换 |

**缺口 B 必须明确记录，而不是被当作已解决：**

```text
"被分类为 non_sony"  !=  "已确认为非 Sony 相机来源"
```

`rtmd` 是**元数据轨**。一个 Sony 录制文件若在进入本工具之前就被 remux 掉元数据
（例如 `-map 0:v -map 0:a -c copy`），`rtmd` 随之消失，分类器会给出 `non_sony`，
于是该文件按非 Sony 分支走 `--avhw`。此时：
* 预期路径上会发生什么：Sony reader 的丢帧缺陷可能触发 → **由完整性闸门捕获**
  （帧数不吻合 → 删除产物 → 一次 `--avsw` 重试）。所以**不会交付错误产物**，
  但会多付一次完整编码尝试；
* 这**不是**分类器"工作正常"，而是它的已知适用边界。闸门是安全网，不是修复。

已实测到、但**本轮刻意未启用**的一条互补信号：`major_brand`（format box）在
元数据剥离后仍然保留。本机语料上的实测（逐个 ffprobe，不是抽样）：

```text
Sony A7M5 / XAVC 语料（a7m5_4ch_speech 去除混入的 DJI 子目录、
                        a7m5_2ch_10bit422、a7m5_4ch_long）
    229 个文件，major_brand 全部 = XAVC
    （同一目录树里另有 9 个 DJI 文件 = isom、1 个重新编码的 H.264 = mp42、
      以及 Air3S 下 9 个 DJI = isom；
      这些按 data 轨（djmd/dbgi）与 major_brand **两法一致**地判为非 Sony）
DJI 语料（Air3S 17 + action4_4x3_long 9）
    26 个文件，major_brand 全部 = isom
```

在这份语料上 `major_brand` 与 `rtmd` **完全不冲突**，且比 `rtmd` 多保留一层
（剥元数据后仍在）。但启用它会改变生产路由——把剥掉元数据的 Sony 文件也导流到
软解——属于**策略决定**，因此本轮只作为发现记录在
`source_contract.py` 的 `cls.finding` 用例里，**未实现为规则**，也未据此修改任何
测试标准。`probe_source()` 目前只把 streams 交给分类器，要用它还需要把 format
tags 一并传入。

理由是一个真实测量：stock 硬件读者在 Sony XAVC 上丢前导帧——`rc=0`、可播放、
**30 帧只出 27 帧**（4:2:0 与 4:2:2 10-bit 均为 27/30，NVEncC 与 QSVEncC 均如此；
`--avsw` 均为 30）。缺陷是**来源特异**的，所以处置也是来源特异的。
**某个 Sony 格式曾在短片段上通过，不构成默认启用硬解的理由。**

`PROVEN` 白名单**不再是准入门槛**，只作为证据保留：命中报
`proven_combination`，未命中报 `native_hw_integrity_ok`，两者都要过闸门。
未测过的 profile 不再被预先拒绝——因为缺陷的来源条件已经被来源分流挡住了，
而真正的判定权在 §8.2 的闸门。

以下条件**仍然**拒绝硬解，且不得为了"多走硬解"而删除：

| 条件 | reason | 性质 |
|---|---|---|
| 请求了时间 seek | `seek_not_equivalent` | 两个 reader 语义不等价（帧数与 PTS 相同、画面不同） |
| 硬件明确拒绝该格式 | `capability_refused` | 实测能力事实（如 QSV H.264 4:2:2 10-bit：`unable to decode by qsv`，读者未被构造） |
| 本运行已记住的设备/格式失败 | `reader_unavailable` | 设备事实，非单文件事实 |

删掉这些不会让硬解"更可用"，只会把一次确定的拒绝推迟到运行期，在那里被读成失败，
并让每个文件多付一次完整编码尝试。

**不存在**"FFmpeg 解码 → `hwdownload` → y4m → NVEncC/QSVEncC stdin"这条路径。
它曾在 `feature/hardware-codec-policy-redesign` 的一轮实现中短暂存在，已按
架构决定移除：rigaya 编码器的硬件解码就是它自己的读端，不可用时退到**同一个
编码器的** `--avsw`，而 `--avsw` 同样由该编码器自己读取源文件。

`--hw-decode` / `--hw-decode-verify` / `--no-hw-autoselect` 三个开关已移除，
且**不提供兼容别名**；路由是内建行为。

**生产不使用研究版 patched 构建。** `tools/avhw/` 被排除在发布包外，且
`encoders.hwdecode.resolve_decode_tool()`（仍按 sha256 校验）只服务于研究线与
历史矩阵；生产编码路径不调用它。`use_decode_binary()` 保留为 argv[0] 的唯一
锚点，二者不一致时拒绝而不是静默接受。

每个 job 写一行 `DECODE_DECISION`，回答"这个文件为什么用 `--avhw` / `--avsw`"：
`source_kind`、`requested_encoder`、`actual_encoder`、`decode_reader`、
`decode_policy`、`route_reason`、`hardware_integrity`、`software_fallback`、
`fallback_reason`、`final_status`。`software_fallback` **只**由完整性拒绝置位；
Sony 的预防性软解是 `route_reason=sony_hardware_decode_safety` +
`software_fallback=False`——把它记成回退是对这次运行的错误陈述。

### 8.2 完整性闸门：`encoders/integrity.py`

闸门存在的理由是一个真实缺陷：stock 硬件读者在 Sony 素材上只吐 `N−3` 帧，
`rc = 0`、无任何错误文本、文件完全可播放。只看"进程成功了吗"的闸门会放它过去
——事实上过去就是放过去的。本机复核（`tools/NVEncC_9.31_x64/NVEncC64.exe`，
Sony XAVC HS 4:2:0 10-bit，源 30 帧）：`--avhw` 得 **27 帧**、`rc=0`；
`--avsw` 得 30 帧。4:2:2 10-bit 同样是 27/30。

| 级别 | 触发 | 检查内容 | 代价 |
|---|---|---|---|
| `count` | rigaya `--avhw` 路径**恒开** | 五方帧数对账 + **读者身份断言** | 一次容器解析 + 两次**输出**解码 |
| `sequence` | 诊断 API（`encoders/integrity.verify_sequence`），**未接入任何 CLI** | 硬件与软件结果**逐帧有序指纹比对** | 多一次完整编码 |

规则是 research 线自己的结论：**以交付容器的实际内容为准，绝不以解码器/读者的
自述为准**。读者的 `N frames` 只作证据记录 —— XAVC 上它按构造就少报
（`FramePosList::setPocAndFix`），信它反而会掩盖要找的丢帧。

闸门不过 → **先删除硬件产物**（`safe_unlink`），再出声，再用 `--avsw` 重跑
同一 format rung，最多一次（`MAX_HW_DECODE_FALLBACKS = 1`）；软解若再失败，
整个文件判失败。**不允许**补帧、重复末帧或裁掉源帧来凑数。

### 8.3 `--seek` 拒绝（`seek_not_equivalent`）

实测（矩阵 HD-D02/D-04/D-05）：带时间 seek 时两个 rigaya 读者**不等价**，
且**两侧都确定性**——帧数与 PTS 序列相同，画面内容不同。补丁不背这个锅
（patched 与 stock `--avhw` 的 seek 输出逐字节相同），这是**既有的读者语义**，
research 线此前没测到，因为它只验过"seek 与 stock 一致"，从未验过
"seek 与 `--avsw` 一致"。

因此：**只要请求了 `--seek`，路由直接拒绝硬件解码**（`seek_not_equivalent`），
走软解（软解在每个 seek 位置上都是精确的）。`--trim` 是读者等价的（逐字节相同），
不受此限制。显式 `--seek 0` 与不 seek 无差别（HD-D06）。

### 8.4 binary provenance（`docs/hardware-decode/toolchain-provenance.json`）

`tests/hwdecode/sources.py::verify_provenance()` 在**任何测试执行前**运行，
逐项校验 sha256 + 版本行 token；**不符即 FAIL，不是 warning**。三类二进制：

* `hardware_decode`：`tools/avhw/` 下的**补丁版**（research build，**不得分发**）
* `software_control`：同一个补丁版跑 `--avsw`
* `stock_control`：`tools/` 下的 shipped 版 —— **负对照**，用来复现 N−3 / N−2 头部丢帧

默认路径必须解析到 shipped build，硬件解码必须解析到 patched build：两个 build
只在行为上不同，误换后要**到丢帧才发现**（`HD-A09`/`HD-B10`）。

### 8.5 与发布包的关系（边界声明）

`tools/avhw/` 与 `docs/` 都不进发布包（`release/build_release.py` 白名单制），
因此在**发布安装**中：

* `--hw-decode auto` 会以 `not_proven` 降级到软解；
* `--hw-decode require` 会明确失败。

**这是设计行为，不是缺陷。** 引用补丁结论时必须带边界：NVEncC 补丁仅在
9.31（`2cb9d810`）验证；QSVEncC 补丁 **runtime-proven on 8.26 pinned
revision, not a general claim for later releases**（8.27–8.30 未检验）。

### 8.6 测试矩阵

`tests/hwdecode/`（85 个用例，A–K 十一类），入口见
[`docs/hardware-decode/README.md`](../hardware-decode/README.md)。三条硬规则：

1. **`exit code = 0` 不是正确性证据**（上面那个 N−3 就是 `rc=0`）。
2. **读者身份必须从工具日志读，不能从命令行推断** —— QSVEncC 在硬件不可用时会
   **静默构造 avsw**，把它记成 hardware pass 等于把整个特性做成假的。
3. **`--frames` 是编码器输入帧数契约，不是解码器输出帧数**（HD-D07/D08）；
   两者混用会让闸门误判。

---

## 9. 输出布局与续跑

* 输出路径由 `core/paths.py::output_path_for()` 决定，`job_id_for()` 生成稳定
  任务标识（续跑依赖它）。
* **日志根目录为 `<output>/logs/`**：`total.log`、CSV、`failed_files.json`、
  `preserve_reports/` 与每文件日志都随输出目录自包含，不再写到输入目录父级。
* 每个文件一个工作目录，含中间件、日志与 `report.json`。硬件编码器的原始
  stdout（`encode.<label>.log`）属于工作目录：成功随 GC 清理，失败保留供排查，
  **不写进成品目录**。
* `--retry-list failed_files.json` 只重跑失败项（`load_retry_list()`）。
* 失败记录 `record_failure()` → 结构化失败清单，供重试与统计。
* `--fresh-log` 清空 `total.log`（默认**追加**）。
* `core/versions.py` 记录工具链版本，供复现与问题定位。

### 9.1 ⚠️ `tools/` 的位置不可变（踩过的坑）

`tools/`（ffmpeg/ffprobe、NVEncC、QSVEncC、GPAC，约 1.3 GB）**被 `.gitignore` 排除**，
即**不受 git 保护**：删除不进回收站、不留记录，缺失时的症状只是"报错找不到 ffmpeg"。

> **2026-09 两次真实事故**：为让 research 工作树共享工具链，在工作树里建了
> `tools` → 主 `tools/` 的 **junction**；随后 `git worktree remove --force`
> 递归删除工作树，把工作树里的**工具链实体副本**一并删除，主 `tools/` 变空。

三条硬规则：

1. **工具链只存在 `F:\1KeyTranscoder\tools\` 一处**，不在任何工作树/临时目录复制或链接它。
   跨位置引用用参数：`--tool-nvencc` / `--tool-qsvencc` / `--ffmpeg` / `--ffprobe` / `--gpac-dir`。
2. **不要用 `Move-Item` 移动 junction**（跟随语义，移动的是目标内容）；动带链接的目录前
   先 `Get-Item <路径> -Force | Select LinkType,Target`。
3. **`git worktree remove --force` 会删除该工作树下的全部内容**（含未跟踪文件）。
   执行前用 `git status --ignored` 列一遍，确认没有要紧东西。

根 `README.md` §依赖 有更完整的说明。

---

## 10. 必须保持的不变量

改代码时这些是硬约束，破坏它们等于破坏项目的核心承诺：

1. **输出目录不得位于输入目录之内**（`production/run.py::main()`，FATAL 退出）。
2. **同一轨道内硬件编码不得变成软件编码。** 降级梯只在同一后端内降级。
3. **保留失败不得静默成功。** Sony 管线只在 `structural_success == True` 时
   才认为完成；否则重建。
4. **（v0.9.24）`--remux` 与 fast restore 的硬约束。** `--remux` 必须总是
   重建容器（不存在“已对齐→源文件字节拷贝”）；Sony 容器元数据恢复只走
   `preservation/fast_restore.py`（in-place 优先、copy 兜底），失败即文件
   失败，**不得**回退被弃用的多趟 GPAC 恢复链；`--channel-sync` 的非
   `applied` 终态只允许音频 no-op，不得丢掉容器重建。`--channel-sync-transparent`
   已删除（未知参数），不得以隐藏别名复活。
5. **档位 JSON 的数值是实测标定值，改动必须走测试集回归**
   （`tests/full_autotest.py`）。
6. **AV1 对 Sony 源不打 XAVC tag。** 元数据保留，但容器不声称 XAVC 合规。
7. **低于 1080p 的素材默认不处理**；channel-sync 只处理 ≥3 条独立单声道 PCM 轨。
8. **（v0.7.1）音频模型不得改变默认音频路径。** `AudioPlan` 未显式接入输出
   决策时，经典路径仍是 `-map 0` + `-c:a copy`，Sony/DJI 仍是 GPAC 音频复制。
9. **（v0.7.1）同步不得破坏原始 stream/channel 身份。** 任何 track 经
   channel-sync 结果回填后，`source_ids` 仍必须能追溯回
   `(stream_index, channel_index)`。
10. **（v0.7.1）未知不得伪装成已知。** `channel_layout` 为空/未知不丢流、
   不冒充标准声道语义；`sample_format` 未知即 `unknown`；`role` 只能显式
   赋值（且必须给 reason），不做任何自动推断。

11. **（v0.7.0）硬件解码默认关闭。** `--hw-decode` 默认 `off`，即 v0.6.2 行为；
   硬件解码只在 `auto`/`require` **且命中 `PROVEN` 白名单**时使用，并且
   **必须**通过完整性闸门才被接受。白名单外一律 `not_proven` → 软解，
   **不得**因为「看起来能用」而放行未测过的 profile。
12. **（v0.7.0）读者身份以工具日志为准，不得从命令行推断。** QSVEncC 在硬件
   不可用时会静默构造 `avsw`；把它记成 hardware pass 等于把整个特性做成假的。
13. **（v0.7.0）请求了 `--seek` 就不得用硬件解码**（`seek_not_equivalent`）：
   两个 rigaya 读者在时间 seek 上不等价（帧数与 PTS 相同、画面不同），
   且补丁不背这个锅（patched 与 stock 输出逐字节相同）。`--trim` 不受限制。
14. **（v0.7.0）binary provenance 不符即 FAIL，不是 warning。**
   `tests/hwdecode/sources.py::verify_provenance()` 在任何测试执行前运行，
   逐项校验 sha256 + 版本 token。
15. **（v0.7.0）`--frames` 是编码器输入帧数契约，不是解码器输出帧数。**
16. **（v0.7.1 P2）Selection / Mapping / Mixing 三者不得混淆。** 选择决定
    「保留什么」，映射决定「按什么顺序输出」，两者都不做样本运算；任何
    「N 源声道 -> 1 输出声道」必须返回 `audio_mix_not_supported`。
17. **（v0.7.1 P2）跨来源身份不得碰撞，且不得丢来源维度。** 声道身份是
    `source_id + stream_index + channel_index`；选择与映射**只改**
    `AudioPlan` 的选择/映射字段，绝不改 `AudioSource` / `AudioStream` /
    `AudioChannel` 的原身份与 `sync`。
18. **（v0.7.1 P2）默认计划必须可识别。** `AudioPlan.is_default` 为真时
    （全选 + `derived` 映射 + `preserve_original`），生产路径继续走旧行为，
    不得因为引入音频规划而自动进入 filtergraph。
19. **（v0.7.1 P3A）时长/EOF 只有一个权威。** `AudioRouter` / `WavExporter` /
    Mixer 都不得自行决定 render duration 或 EOF：一律来自
    `core/audio_timeline.AudioTimeline`。输出样本数严格 `= frame_count`，
    `chunk_frames` 不得影响结果。
20. **（v0.7.1 P3A）缺数据一律是确定性静音。** 短 source 的缺失区间补
    `float32 0.0`（**不是** NaN、**不**循环、**不**复制末样本）；长 source
    不因为别的 source EOF 而截断。
21. **（v0.7.1 P3A）offset 只在唯一入口换算，方向由实测钉死。**
    `timeline = source − offset`（`source_to_timeline()`）；只有
    `status=success` 的固定整数 offset 被应用，**不重新估计 delay**
    （不重写 GCC-PHAT）。`core/channel_sync.py` 的算法与阈值一字不改。
22. **（v0.7.1 P3A）解码不得隐式重排/混音声道。** 解码命令行必须带 identity
    `channelmap`；canonical 中间格式是 float32，满量程归一不得改变原始数据
    语义（sample_rate / 声道数仍由 source model 给出）。
23. **（v0.7.1 P3A）不偷偷 resample。** 同一 render 内采样率不一致即
    `audio_sample_rate_mismatch` 拒绝。
24. **（v0.7.1 P3A）WAV 头部必须准确。** `data_size` / `riff_size` 按实际写出的
    字节数回填；写入样本数与声明不符 → `audio_wav_write_failed` 且不留半成品。
25. **（v0.7.1 P3B）Mixing 不得重新定义 EOF / 时长。** 混音与路由共用
    `AudioTimeline`；短输入在混音里同样按 §EOF 策略补静音，不终止整个 render。
26. **（v0.7.1 P3B）不自动归一化。** 超范围样本按明确的 `ClipPolicy` 处理
    （`detect` / `hard_clip` / `error`），并如实记录 `clip_count`；
    增益只能是 `MixBus` 上的有限非负线性系数，绝不写回源声道模型。
27. **（v0.7.1 P3B）WAV exporter 不实现 mixing。** 混音与导出解耦：路由图与
    混音图暴露同一"逐块 float32"接口，只换节点。
28. **（v0.7.1 RC1）输出权威只有 `AudioTimeline`。** 混音图的输出声道身份是
    `mixN`（不是源声道），任何"逐输入事实"统计都必须查**未混音的 base
    timeline**（`AudioRenderResult.silence_samples` 曾因传错 timeline 而恒报
    满，见 §6.1.11）。`AudioMapSpec` 只描述 `-map` / stream-copy /
    channel-filter 路径，`strategy == MIXING` 表示必须转入 PCM 图。
29. **（v0.7.1 RC1）冻结边界必须写明。** §6.1.12 列的内部/预留对象
    （`AudioPlan.channel_map` / `wav_outputs`、`AudioOutputSpec.kind`、
    `AudioMixer.output_format` / `frames()` / `render_to()`、
    `AudioPCMReader.read()` 的线程安全边界）不得被当作对外契约；
    序列化字段的新增/删除遵循 §6.1.13。
30. **（v0.8.0）未知不得伪装成已知：格式分类只有两个取值。** 认不出的 codec
    归 `COMPRESSED`（保守：不主动解码 + 重编码），且归类出现在报告里；
    不存在第三种"不知道"状态，也不存在按位深/`sample_fmt` 猜格式的第二套判据。
31. **（v0.8.0）alignment 从不猜 reference。** `enabled`/`auto` 只表示"允许进入
    alignment pipeline"；reference 只能由 `SyncPlan.reference_channel_id` 显式
    给出，没有它就不产生 offset、也不改动计划。
32. **（v0.8.0）compressed 不为了 alignment 自动重编码。** 默认路径原样保留该流；
    显式要求时给出 §5 的 warning 并走 decode → PCM → align → re-encode。
    禁止用"压缩包上的时间戳平移"冒充样本级对齐。
33. **（v0.8.0）输出 codec 的优先级链是 `manual > source > encoder default`。**
    "没写"与"写成了默认值"必须可区分（`ExplicitFormat`）；PCM 输入默认输出 PCM；
    lossless 输出带 bitrate 一律拒绝。
34. **（v0.8.0）mapping 不因 alignment 或重编码改变。** 输出流结构与每条流的
    声道集合只由 `mapping` / selection 决定；alignment 只移动样本时间轴。
35. **（v0.8.0）输出结构不得丢声道。** `Σ len(group) == len(effective_mapping)`
    必须成立，否则报 `audio_grouping_channel_lost`；奇数剩余保留而不是丢弃或复制。
36. **（v0.8.0）有 alignment 平移时整份输出共用一份 render window。**
    `-map` + stream copy 没有时间原点可言，混用会让"对齐"在容器里失效；
    因此一旦产生非零 offset，所有输出流都由 render 产出并共用同一份 window。
37. **（v0.8.0）外挂音频只走既有模型。** 发现层只产出 `AudioSource` /
    `AudioStream`；没有 `ExternalAudioPlan` / `ExternalAudioTrack` /
    `ExternalAudioChannel`，外挂音频也不得绕过 `AudioPlan` 直接拼 `-map`。

---

## 11. 与历史文档不一致之处（以本文档为准）

| 历史说法 | 出处 | 实际 |
|---|---|---|
| "`core/` 54 文件、`encoders/` 24 文件、`preservation/` 46 文件" | `docs/README.md` 目录树 | **46 / 13 / 20** 个 `.py`（2026-11-25 实测，含 v0.9.24 新增 `core/autoselect.py`），另有 `production/` 7 个 `.py`（v0.9.24 起含 `cli` / `run` / `encode` / `repair_mode` / `dji_stage`） |
| "`core/` 含 `sync_estimate` …" 但列表遗漏 `models.py`、`postprobe.py`、`dashboard_ui.py`、`mp4_channel_sync.py`、`version.py` | `docs/README.md` | 实际 37 个模块见 §12（v0.7.1 新增 9 个 `audio_*`，v0.8.0 新增 `audio_execution` / `audio_retention` / `audio_encode` / `audio_request` / `output_compose` / `audio_format` / `audio_external` / `audio_output_structure`） |
| "NVEncC … ✅ 生产默认" | `README.md` 编码器矩阵 | v0.6.2 起为**能力优先自动选择**（NVENC→QSV→x265），无固定默认 |
| "生产路径恒用 `--avsw` 软解" / "硬件解码不可达（`--avsw` 字面量）" / "integration 未开始" | 本文档 §2.1、§8（v0.6.2 版）与硬件解码 research 归档 | **已被 v0.7.0 推翻（v0.7.0 已于 2026-09-14 并入 main）**：硬件解码已接入 `--hw-decode off\|auto\|require`，带 runtime-proven 白名单、完整性闸门与 `--seek` 拒绝。**默认仍是 `off` = 软解**，所以"默认行为未改"这一半仍然成立。以本版 §8 为准 |
| "音频模型只有 Phase 1（4CH 已是全部场景）" | 本档 §6.1（v0.7.1 P1 版） | **已被 Phase 2/3A 扩展**：Phase 2 新增 `AudioSource`（media/wav/external）、三维声道身份、Selection、Channel Mapping、`AudioOutputTrack`、`AudioMapSpec`；Phase 3A 新增 `AudioTimeline`（时长/EOF/offset 唯一权威）、`AudioPCMReader`（canonical float32）、`AudioRouter`（无混音）、`WavExporter`、`AudioOutputSpec`。Phase 1 的「4CH 流不塌缩」「同步不改身份」等结论仍然成立 |
| 各文档中 "当前版本 `v0.6.2`" | 根 `README.md` 等 | `main` 现为 **v0.8.0**，且已含 v0.7.0 hardware-decode integration 与 v0.7.1 音频模型（`v0.7.0`/`v0.7.1` ∈ ancestors(`main`)）；`v0.6.x` 的说法仅描述 v0.6 线的能力基线 |
| "v0.7.1 音频链路没有 CLI / 只渲染 WAV, 不能编码 mux 进 MP4" | 根 `README.md`（v0.7.1 版） | **已被 Phase 4A/4B/4C 推翻**：音频保留、编码与容器编排都已接入生产入口，唯一入口是 `--audio-plan`（默认不启用）；v0.8.0 又在其上加了格式感知 alignment、编码继承与外挂音频 |

---

## 12. 文件地图

| 路径 | 行数 | 职责 |
|---|---|---|
| `1kt.py` | 29 | **薄进程入口**（v0.9.24）：转调 `production/run.py::main()`，退出时清理 dashboard 控制台与 DJI staging |
| `production/run.py` | 1233 | **主入口编排**（v0.9.24，原 `1kt.py::main`）：工具链解析、模式分派（repair/remux/正常）、正常转码管线编排 |
| `production/cli.py` | 628 | **CLI 参数定义唯一来源**（v0.9.24）：`parse_args()`、`_build_channel_sync_opts()`（编码/remux 两入口共用，防漂移） |
| `production/encode.py` | 1208 | **编码路径实现**（v0.9.24，原 `1kt.py`）：`encode_one` / `encode_one_sony` / `encode_one_dji_x265`、音频计划接手 `_apply_audio_plan` / `_audio_plan_handoff` |
| `production/repair_mode.py` | 86 | **`--repair` 模式入口**（v0.9.24）：转调 `scripts.archive_repair.run_repair`、scratch 管理 |
| `production/dji_stage.py` | 160 | **DJI 渐进 staging 进程级登记**（v0.9.24）：`prepare_staging` / `cleanup_staging` / `mark_staging` / `release_staging` |
| `core/autoselect.py` | 79 | **默认后端自动选择**（v0.9.24）：`AUTOSELECT_ORDER` / `hw_encoders_available` / `resolve_default_backend`（NVENC→QSV→x265，每级真实探测） |
| `scripts/watchfolder.py` | 142 | 轮询批处理入口（转调 `1kt.py`；`start.bat` 调用它） |
| `scripts/archive_repair.py` | 1898 | 归档修复 CLI（`check` / `repair`）；`1kt.py --repair` 经 `scripts.archive_repair` 复用 |
| `scripts/dji_join.py` | 188 | DJI 多输入根 / `--join-only` 包装（转调 `1kt.py --dji-join`） |
| `scripts/__init__.py` | 9 | 使 `scripts` 成为可导入包（`from scripts import archive_repair`） |
| `configs/`（10 个 JSON） | — | **运行时档位/缩放配置**（v0.9.24 起从根目录迁入）：`x265(.json/_scaling)`、`nvenc`、`nvenc_av1`、`qsv`、`qsv_aligned`、`qsv_av1`、`svtav1`、`svtav1_scaling`、`vce`（预留未接） |
| `core/batch_hw.py` | 1966 | 硬件批量：降级梯、三条源路径、并发池、失败记录、**硬件解码接线与完整性闸门调用** |
| `core/channel_sync.py` | 1038 | 延时补偿主算法与阈值 |
| `core/audio_models.py` | 2158 | **v0.7.1** 音频模型：Source/Stream/Channel/Track/Plan/Sync（纯数据） |
| `core/audio_plan.py` | 1771 | **v0.7.1 P2** 规划层：Selection / Channel Mapping / Validation / AudioMapSpec / **公开 `effective_mapping()`**（输出顺序定义，Timeline 与 spec 共用） |
| `core/audio_probe.py` | 328 | **v0.7.1** 音频 Probe 适配层（raw stream → 模型，含来源维度） |
| `core/audio_timeline.py` | 1212 | **v0.7.1 P3A** AudioTimeline / RenderPolicy / EOF·offset 唯一权威 |
| `core/audio_pcm.py` | 665 | **v0.7.1 P3A** PCM Reader：ffmpeg → canonical float32（chunked） |
| `core/audio_route.py` | 530 | **v0.7.1 P3A** 通道路由：纯样本搬运（无混音） |
| `core/audio_wav.py` | 935 | **v0.7.1 P3A** WAV writer/reader（PCM16·24·32 / float32 / EXTENSIBLE） |
| `core/audio_process.py` | 685 | **v0.7.1 P3A/P3B** 处理图：AudioOutputSpec + run_audio_render 编排（路由/混音换节点；静音统计走 base timeline） |
| `core/audio_mix.py` | 832 | **v0.7.1 P3B** PCM 混音：MixBus/MixSink/MixGain + AudioMixer（float32 累加 / 检波 / ClipPolicy） |
| `core/audio_execution.py` | 384 | **4A** 执行图判定唯一权威（NONE / STREAM_COPY / PCM_ROUTE / PCM_MIX）；v0.8.0 起"带非零 offset 的声道不可 copy" |
| `core/audio_retention.py` | 576 | **4A** 选择性 MP4 音频保留规格（`-map` + copy，纯声明） |
| `core/audio_encode.py` | 826 | **4B** PCM → 编码产物契约；v0.8.0 加入 `OPUS`、AAC 改 MP4 容器、`shared_render_window()`、容器无关的帧数读取 |
| `core/output_compose.py` | 539 | **4B** 容器编排层（既不属于音频域也不属于视频域） |
| `core/audio_request.py` | 534 | **4C / v0.8.0** `--audio-plan` JSON → 既有 AudioPlan（alignment / sync / mapping / external 为加法式扩展） |
| `production/output.py` | 1264 | **4C / v0.8.0** 跨域编排：格式策略 + alignment + 输出结构 + 逐组产出 + 容器编排 |
| `core/audio_format.py` | 754 | **v0.8.0** 输入格式分类（PCM/compressed）+ alignment 策略 + 输出编码优先级链 |
| `core/audio_external.py` | 514 | **v0.8.0** 外挂音频发现（文件名规则 + 确定性排序）与并入既有 AudioSource |
| `core/audio_output_structure.py` | 540 | **v0.8.0** 有效映射 → 输出流结构（source / independent / grouped） |
| `core/sync_estimate.py` | 786 | GCC-PHAT 时差估计 |
| `core/logging_utils.py` | 493 | 分层日志 + 缩放 CSV |
| `core/probe.py` | 438 | 源探测（v0.7.1 起 `-show_entries` 增加 `stream_tags`） |
| `core/mp4_channel_sync.py` | 369 | MP4 音频轨重建 |
| `core/scaling.py` | 347 | 缩放规则引擎 |
| `core/config.py` | 324 | 工具链与 JSON 解析（v0.7.0 起含硬件解码 binary 解析；v0.9.24 起 `resolve_config_file` 先找项目根、再找 `configs/`，兼容旧根路径） |
| `core/versions.py` | 221 | 工具链版本记录 |
| `core/postprobe.py` | 155 | 编码后复探 |
| `core/sync_fix.py` | 154 | 样本移位实施 |
| `core/models.py` | 136 | PRESETS / EffectiveParams / SourceInfo |
| `core/dashboard.py` | 116 | 进度面板 |
| `core/color.py` | 107 | 色彩元数据处理 |
| `core/dashboard_ui.py` | 107 | 面板 UI |
| `core/paths.py` | 89 | 发现/命名/工作目录 |
| `core/source_classifier.py` | 76 | 效率分类 |
| `core/version.py` | 30 | 版本字符串 |
| `encoders/integrity.py` | 539 | **v0.7.0** 硬件解码完整性闸门（count / sequence 两级） |
| `encoders/hwdecode.py` | 428 | **v0.7.0** 硬件解码能力路由 + 白名单 + reason codes |
| `encoders/hw.py` | 395 | `plan_initial_format()`：兼容包装，委托 `encoders/format_policy.py` |
| `encoders/format_policy.py` | 161 | **唯一输出格式策略**：默认所有输出 10-bit；色度跟随输入，能力不支持时降 420；`--output-depth`/`--output-chroma` 手动覆盖；mono 明确拒绝；AV1 420-only |
| `core/remux.py` | 900+ | **`--remux` 唯一无损容器入口（v0.9.24）**：自动识别 Sony XAVC / DJI / generic（generic 仅 `--remux --channel-sync`）；`--channel-sync` 可选音频对齐（非 `applied` 终态音频 no-op、容器照常重建）；Sony 容器恢复统一走 `preservation/fast_restore.py`；DJI 原生轨道重建保留 djmd/dbgi/tmcd；`--dji-join` 先无损连接分段；`--check` 三档硬校验 + 失败删产物重试一次；`--jobs`/`--keep-work` 支持 |
| `encoders/x265.py` | 300 | x265 后端（`x265_pix_fmt()` 走统一策略） |
| `encoders/svtav1.py` | 249 | SVT-AV1 后端（`av1_pix_fmt()` 统一 420/10） |
| `encoders/caps.py` | 215 | `--check-features` 能力探测 |
| `encoders/nvencc.py` | 162 | NVEncC 后端（读者由 `--hw-decode` 决定，默认 `--avsw`） |
| `encoders/qsvencc.py` | 157 | QSVEncC 后端（同上） |
| `encoders/base.py` | 80 | 后端接口 |
| `preservation/isobmf.py` | 752 | ISO-BMF 底层读写 |
| `preservation/policy.py` | 166 | **唯一元数据保留策略**：硬件/软件共用（Sony rtmd / DJI Action / --no-metadata / 分段连接） |
| `preservation/dji.py` | 693 | DJI 保留 |
| `preservation/selfcheck.py` | 556 | `--check full` 自检 |
| `preservation/sony.py` | 499 | Sony 保留 |
| `preservation/validate.py` | 486 | 验证 |
| `preservation/pipeline.py` | 401 | Sony 管线编排（幂等/续跑）；v0.9.24 起容器重建改走 fast restore |
| `preservation/fast_restore.py` | 800+ | **（v0.9.24 唯一 Sony 容器恢复路径）** 字节级一次顺序读写重建容器层：`fast_restore_inplace`（只补 ftyp/moov/uuid/meta，mdat 不动）/ `fast_restore_from_stage`（copy 兜底）/ `verify_fast_restore_structure`；多趟 GPAC 恢复链已弃用 |
| `preservation/transparent_restore.py` | 200+ | Sony 容器恢复编排：`restore_sony_container`（v0.9.24 推荐名，`restore_after_transparent_remux` 为兼容别名）；只走 fast restore，失败抛异常由调用方判失败；`set_fast_restore_mode()` 为兼容垫片 |
| `preservation/quality.py` | 383 | 质量校验 + Gyroflow |
| `preservation/gpac.py` | 379 | GPAC 容器后端 |
| `preservation/checker.py` | 179 | `--check` 分级驱动 |
| `preservation/poc_video.py` | 148 | POC 视频处理 |
| `preservation/models.py` | 145 | PreservationBundle 等数据结构 |
| `preservation/gyroflow.py` | 138 | Gyroflow 定位与调用 |
| `preservation/colour.py` | 100 | 保留侧色彩处理 |
| `preservation/backends.py` | 57 | 后端选择 |
| `preservation/audio_sync.py` | 53 | 保留管线内的音轨同步 |
| `tests/hwdecode/harness.py` | 4256 | **v0.7.0** 硬件解码集成测试矩阵驱动与全部用例实现 |
| `tests/hwdecode/probe.py` | 629 | 容器/读者探针（帧数、PTS、指纹、读者身份） |
| `tests/hwdecode/checks.py` | 568 | 矩阵断言原语 |
| `tests/hwdecode/runners.py` | 405 | 编码调用封装（reader/seek/trim/frames 契约） |
| `tests/hwdecode/sources.py` | 239 | **provenance 校验**（sha256 + 版本 token，不符即 FAIL） |
| `tests/hwdecode/fixtures.py` | 238 | control fixtures 生成 |
| `tests/hwdecode/inventory.py` | 80 | 语料盘点 + fixture 刷新 |
| `tests/hwdecode/matrix.json` | 351 | **机器可读矩阵**（85 用例，与 harness 双向漂移检查） |
| `tests/full_autotest.py` | 6505 | 全量自动回归（档位改动的唯一依据） |
| `tests/run_selfcheck.py` | 189 | 自检驱动 |
| `tests/sony_selfcheck.py` | 21 | Sony 自检入口 |
| `release/build_release.py` | — | 发布包构建（allowlist；v0.9.24 起打包 `configs/` 与 `scripts/`） |
| `release/verify_package.py` | — | 发布包校验（必需条目含 `configs/`、`scripts/`） |
| `release/logs/` | — | 构建/校验日志（v0.9.24 起集中于此；`release/` 整体不入包） |

> 行数为 `main` @ 2026-09-14（v0.7.0 hardware decode + v0.7.1 音频模型并入后）
> 实测值，随代码演进会漂移；结构以函数名与职责为准。**v0.9.24（2026-11-25）
> 追加/更新了 `1kt.py`（薄入口）、`production/{run,cli,encode,repair_mode,
> dji_stage}.py`、`core/autoselect.py`、`core/remux.py`、
> `preservation/{pipeline,fast_restore,transparent_restore}.py` 行，以及
> `scripts/`（watchfolder / archive_repair / dji_join）与 `configs/` 的目录行。**

---

## 13. 相关文档

| 主题 | 文档 |
|---|---|
| 用法、编码器矩阵、发布包 | 根 `README.md` |
| 文档分类索引 | `docs/README.md` |
| 评估汇总与决策 | `docs/FINAL_REPORT.md` |
| 硬件后端设计定稿与踩坑 | `docs/design/hardware_backend_design.md` |
| 降级链与回退演练 | `docs/design/implementation_report.md` |
| channel-sync P1 设计 | `docs/design/channel_sync_p1.md` |
| **v0.9.24：`--remux --channel-sync` / fast restore 迁移** | [`docs/release_notes_v0.9.24.md`](../release_notes_v0.9.24.md)（草稿） |
| fast restore 实现与 50 GiB 验证记录 | `docs/design/transparent_remux_fast_restore.md` |
| HEVC 4:2:2 Rext 兼容矩阵 | `docs/design/hevc_422_rext_compatibility.md` |
| 后端选型评估 | `docs/evaluation/*` |
| **硬件解码 integration（已并入 main）** | [`docs/hardware-decode/`](../hardware-decode/README.md) ★ 主交付物 `integration-test-matrix.md` |
| 硬件解码 research（已封存） | `olddocs/docs/hardware-decode/` |
| v0.7.1 音频模型（Phase 1 + Phase 2 + Phase 3A） | [`docs/release_notes_v0.7.1.md`](../release_notes_v0.7.1.md) |
| 历史代码快照 | `olddocs/backup/` |
