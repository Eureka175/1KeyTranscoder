# 1KeyTranscoder v0.9.24 发布说明（prerelease）

> 2026-11-30 · **状态：prerelease。** `--remux` 成为唯一无损容器入口；旧透明模式
> 并入 `--remux --channel-sync`；CLI 开关 `--channel-sync-transparent` 删除；
> Sony 容器元数据恢复统一走 `preservation/fast_restore.py`。
>
> `VERSION=0.9.24`；提交后由 `release/build_release.py` 生成 self-contained
> prerelease 包，并以 `v0.9.24` tag 记录。长时音频对齐的 CUDA 优化见 §1.11、
> §7.6；C1305/C1306 输出 SHA256 parity 与 C1305 advanced 已通过。

## 1. 变更摘要

### 1.1 CLI 破坏性变更

- **删除 `--channel-sync-transparent`**。旧命令现在直接报未知参数错误
  （argparse `unrecognized arguments`，退出码 2）；**没有隐藏别名，也没有
  兼容警告**。
- 旧透明模式（“只改音频、不编码视频”的剪辑前预处理）的能力并入
  **`--remux --channel-sync`**。

### 1.2 `--remux`：唯一无损容器入口，总是执行

- `--remux` **总是重建容器、去掉 padding**（Sony 128 MiB 录制 chunk 的尾部
  空洞、DJI 分段容器空洞等）。v0.9.24 起不再存在“全部已对齐时字节拷贝源
  文件”“失败时输出=源文件原样拷贝”这类路径。
- `--channel-sync` 是**可选**的音频对齐：只有对齐状态为 `applied` 时才替换
  被修正（fixed）的音轨；`already_aligned` / `not_eligible` /
  `two_channel_only` / `mixed_audio_skip` / `measure_failed` /
  `tool_missing` 等终态一律**自动 no-op**（音频原样），容器仍照常重建。
- Sony / DJI 文件在 `--remux` 下**自动识别**（Sony 按 `rtmd`、DJI 按
  `djmd`/`dbgi`/`tmcd`）；DJI 不需要 `--dji-join` 才被识别，未分组的 DJI
  单文件也做无损容器重建。`--dji-join` 只表示“先无损连接分段，再重建”。
- 非 Sony / 非 DJI 的 MP4/MOV（**generic 分支**）**仅在
  `--remux --channel-sync` 组合下启用**；`--remux` 单独用于非 Sony/DJI 文件
  时仍明确拒绝（保持“仅支持 Sony camera files”的报错语义）。

### 1.3 源类型与组合支持

| 源 | `--remux` | `--remux --channel-sync` | 说明 |
|---|---|---|---|
| Sony XAVC（`rtmd`） | ✅ | ✅（PCM 多轨布局） | `rtmd`/`nrtm`/vendor `uuid`/`tref`/XAVC brand 经 fast restore 恢复 |
| DJI（`djmd`/`dbgi`/`tmcd`） | ✅（自动识别） | ✅（布局合格时） | 加 `--dji-join` 时先无损连接分段再重建；DJI Action 通常 AAC 2ch → `not_eligible` → no-op 后照常 remux |
| generic MP4/MOV（非 Sony/DJI） | ❌ 明确拒绝 | ✅（仅此组合） | `--no-metadata` 被忽略，保留非音视频轨 |

`--remux --channel-sync` 与 `--remux --dji-join --channel-sync` 都支持；
`--channel-sync` 与 `--dji-join` 不再互斥（旧 `--channel-sync-transparent`
与 `--dji-join` 互斥的限制随开关删除而消失）。

### 1.4 `--no-metadata` 及其组合

- `--no-metadata` 可与 `--channel-sync` 组合。组合时**先对齐音频，再剥
  元数据/数据轨**（输出为视频+音频）。
- Sony / DJI：仍剥 `rtmd`/`nrtm`/vendor `uuid`/`tref`/`XAVC brand`（Sony）
  与 `djmd`/`dbgi`/`tmcd`（DJI），校验降为**容器/帧 + 音频流**。
- generic：`--no-metadata` **忽略**——不剥任何流，保留非音视频轨
  （data/字幕/时间码等）。

### 1.5 校验与重试（Sony XAVC / DJI 与 v0.9.23 一致）

- remux 为**硬校验**：校验失败删除产物 → 重试 remux 一次 → 第二次失败才
  标记文件失败。
- `--check` 三档语义不变（`basic` 默认 / `advanced` / `full`）；`full` 的
  PSNR/SSIM 对 stream-copy 视频为 `SKIPPED_NOT_APPLICABLE`。
- generic 分支固定做硬校验（帧数/fps、视频 packet payload 逐包一致、
  音频流签名；音频未被对齐替换时还要求音频 payload 逐包一致），不随
  `--check` 级别升降。
- 校验异步、单 verifier 槽位：等待 `--check` 不占用 remux 工作槽位。

### 1.6 容器恢复统一 fast restore

- Sony 容器元数据恢复**全部**改走 `preservation/fast_restore.py`：
  - **in-place 优先**：GPAC 平铺写最终文件，只补 `ftyp`/`moov`/`uuid`/
    file-level `meta`，mdat 不动；
  - **copy 兜底**：in-place 不适用或失败时，对同一个 GPAC 产物做一次顺序
    读写重建；
  - 两者都失败 → 该文件失败，**不再回退多趟 GPAC 恢复**。
- 旧的多趟 GPAC 恢复链（`-new` → `-ref`(reconstruct) → `-flat` → `-brand`
  → uuid 插入 → item_type 补丁）**弃用，不再被任何生产路径调用**；它也不
  再作为快速路径失败后的回退。
- **编码路径（Sony 保留管线）同样切换**到 fast restore；AV1 编码路径用
  `ftyp_from_source=False` 保留 stage 自己的 `av01` ftyp，不回写 XAVC brand
  （元数据照常恢复）。
- 边界：`place_final` 的 MOV→MP4 单趟容器转换是既有的编码产物落盘步骤，
  **不属于**上述“元数据恢复链”，本版没有删除它。

### 1.7 长镜头时变后备（行为不变）

- `core/channel_sync` 的 long-take 时变后备（报告
  `long_take.path=time_varying`）保持不变，仍可通过
  `--remux --channel-sync` 到达。
- 显式 `--channel-sync-tv*`（opt-in 逐窗修正）在 remux 下**接受**，与编码
  路径同语义（`--channel-sync-tv` 隐含 `--channel-sync`；缺
  `--channel-sync-tv-policy` / `--channel-sync-tv-coordinate` 时 channel-sync
  以 `tv_not_configured` 拒绝该时变路径并保持原音频，容器照常重建）。显式
  tv 开关与默认自动 long-take 后备**不是互斥关系**。
- `--channel-sync-groups` / `--channel-sync-accurate` / `--channel-sync-tv`
  在 remux 下同样隐含 `--channel-sync`（与编码路径一致）。
- C1305/C1306 全片长镜头漂移回归由 Lead 单独执行；本文件**不声称已重跑**。

### 1.8 互斥、调度与工作目录

- `--remux --audio-plan` **仍被拒绝**（两者对最终音频各有主张，不静默取
  舍）。
- `--jobs` 语义不变：`N`/`auto` 只控制 remux 工作槽位；channel-sync 的音频
  测量是进程级全局 gate=1（测量内部自带估计进程池），不会出现 N 个文件
  同时解码/测量音频。
- remux 支持 `--keep-work`：成功后也保留
  `<output>/.1ktwork/<job_id>/`（含 channel-sync JSON、音频中间文件、
  validate 等）。失败时 work dir 本来就会保留（只有成功才删）。

### 1.9 内部结构（不影响 CLI）

`1kt.py` 收敛为**薄进程入口**（进程入口 + 退出清理），原内容拆到：

- `production/cli.py` — 参数定义唯一来源（含 `_build_channel_sync_opts`，
  编码路径与 `--remux --channel-sync` 共用，防止两个入口漂移）；
- `production/run.py` — 模式分派与正常转码管线编排；
- `production/encode.py` — 编码路径实现（`encode_one*`、音频计划接手）；
- `production/repair_mode.py` — `--repair` 模式；
- `production/dji_stage.py` — DJI 渐进 staging 的进程级清理；
- `core/autoselect.py` — 默认后端能力优先自动选择。

CLI 参数、日志契约与输出行为**不因这次拆分改变**；维护者文档见
`docs/design/architecture.md` §1/§3/§12。

### 1.10 仓库布局整理（`configs/`、`scripts/`、`release/logs/`）

v0.9.24 同时整理了仓库根目录：

- **配置 JSON → `configs/`**：`x265.json` / `x265_scaling.json` / `nvenc.json` /
  `nvenc_av1.json` / `qsv.json` / `qsv_aligned.json` / `qsv_av1.json` /
  `svtav1.json` / `svtav1_scaling.json` / `vce.json` 共 10 个 JSON 从根目录
  迁入；**根目录不再有 `*.json`**。`core/config.py::resolve_config_file()`
  已更新：显式 `--config` 的绝对路径按原样解析、相对路径先相对项目根、再找
  `configs/<name>`；默认 profile 先找项目根（**兼容旧布局**）、再找
  `configs/`。因此 `--config x265.json` 这类旧写法仍能解析到
  `configs/x265.json`。
- **辅助脚本 → `scripts/`**：`watchfolder.py`、`archive_repair.py`、
  `dji_join.py`（+ `scripts/__init__.py`）。`start.bat` 已改为
  `python scripts\watchfolder.py`；`1kt.py --repair` 内部走
  `from scripts import archive_repair`。**破坏性**：直接调用
  `python watchfolder.py` / `python archive_repair.py` /
  `python dji_join.py` 的旧命令不再可用，需加 `scripts/` 前缀（或
  `python -m scripts.<name>`）。
- **release 日志 → `release/logs/`**：`release_build_v0.9.22/23.log`、
  `release_verify_v0.9.22/23.log` 从根目录移入该目录（`release/` 整体不入包）。
- **发布包 allowlist 同步**：`scripts/` 与 `configs/` 现在**入包**（顶层必需
  条目/目录），根目录不再用 `*.json` 通配；`release/verify_package.py` 的
  必需条目包含 `configs/x265.json` 等与 `scripts` / `configs` 目录。

### 1.11 GPU 长时音频对齐优化（输出 parity 不变）

本版保留并默认启用了长时 channel-sync 的 CUDA 优化：

- exact `RefineBatchEngine` window refine batch；
- window surface 的 pinned host buffer（`KTS_GPU_PINNED_WINDOWS=1`）；
- window 双缓冲 prefetch（`KTS_GPU_WINDOW_PREFETCH=1`）；
- GPU residual exact refine，并用 `_RESIDUAL_GPU_LOCK` 串行化 long-take unit
  的 residual GPU 阶段（`KTS_GPU_RESIDUAL_REFINE=1`）；
- residual/apply/polarity CPU workers 与并行 audio stream 输出保持。

验证结果（详见 §7.6）：

- C1305 basic：69.43 / 69.85 s，SHA `281ADB…DE87`；
- C1306 basic：59.66 / 60.04 s，SHA `1DD49C…2DEE`；
- C1305 advanced：PASS，45/0/0，Gyroflow PASS，SHA 不变；
- GPU active 约 19–21%。

GPU polarity/stereo、单次多输出音频解码、Intel Arc iGPU OpenCL 路径均未默认
启用；Intel iGPU 在探索中触发过 GPU HANG，路径保持暂停。

## 2. CLI 破坏性变更与迁移指引

| 旧命令（≤ v0.9.23） | v0.9.24 新命令 |
|---|---|
| `--channel-sync-transparent` | `--remux --channel-sync` |
| `--channel-sync-transparent --keep-work` | `--remux --channel-sync --keep-work` |
| `--channel-sync-transparent --channel-sync-tv --channel-sync-tv-policy … --channel-sync-tv-coordinate …` | `--remux --channel-sync --channel-sync-tv …`（同语义） |
| `--channel-sync-transparent --audio-plan x.json`（旧：计划接管，透明让位） | **不再支持**：`--remux` 与 `--audio-plan` 互斥；改用编码路径 `--encoder … --audio-plan x.json` |
| `--remux`（Sony） | 不变；内部改走 fast restore |
| `--remux --dji-join` | 不变；DJI 现在也可以只 `--remux`（无需 join） |
| `python archive_repair.py check/repair …`（根目录） | `python scripts/archive_repair.py …`（`1kt.py --repair` 不受影响） |
| `python dji_join.py …` | `python scripts/dji_join.py …` |
| `python watchfolder.py …` | `python scripts/watchfolder.py …`（`start.bat` 已同步） |
| 读取根目录 `x265.json` / `qsv.json` 等 | 文件在 `configs/`；`--config` 解析仍兼容旧根路径，推荐写 `--config configs/x265.json` |

迁移注意：

- 输出**不再保证**“全对齐时与源文件 SHA256 相同”；旧脚本若依赖该等式，
  应改为检查报告终态（`status` / `decision`）与容器/音频校验结果。
- 旧透明模式“文件级失败 → 输出=源文件原样拷贝”的 fallback 不再存在：新
  语义是**容器照常重建、音频原样**；只有 remux/校验真正失败才标记 failed。
- 旧 `--channel-sync-transparent` 命令现在会以“未知参数”退出（rc=2），请
  按上表替换，不要依赖任何隐藏别名。
- 旧根路径脚本命令（`python archive_repair.py` 等）会因文件不存在而失败；
  配置 JSON 也不再位于根目录（`resolve` 兼容读取旧根路径，但文件本身已
  移入 `configs/`）。

## 3. `--remux --channel-sync` 数据流（简）

```text
remux_main()
 ├─ 源分类          Sony XAVC (rtmd) / DJI (djmd|dbgi|tmcd) / generic (仅组合)
 ├─ --dji-join      ProgressiveStager 无损连接分段（渐进 staging，先连后重建）
 ├─ --channel-sync  run_channel_sync(...)
 │                    applied           → fixed 轨重生成；untouched/already_aligned 轨 stream copy
 │                    非 applied 终态    → no-op：音频原样，继续 remux
 ├─ 容器重建
 │                    Sony   → preservation.fast_restore（in-place 优先 → copy 兜底；失败=文件失败）
 │                    DJI    → GPAC 原生轨道复制（flat 落盘，保留 djmd/dbgi/tmcd）
 │                    generic→ GPAC 原生轨道复制（flat 落盘）
 ├─ 校验            --check 三档、异步单槽；失败删产物 → 重试一次 → failed
 └─ 收尾            XML sidecar（Sony/DJI 且未 --no-metadata）/ --jobs / --keep-work
```

## 4. 使用示例

```powershell
# 只重建容器（Sony / DJI 自动识别）
python 1kt.py --input "D:\SonyClips" --output "D:\SonyClips_remux" --remux

# 重建容器 + 可选音频对齐（原 --channel-sync-transparent 的替代）
python 1kt.py --input "D:\SonyClips" --output "D:\SonyClips_remux" --remux --channel-sync --headless --jobs 1 --keep-work

# DJI 分段：先无损连接，再重建容器（可选音频对齐）
python 1kt.py --input "D:\DJI" --output "D:\DJI_remux" --remux --dji-join
python 1kt.py --input "D:\DJI" --output "D:\DJI_remux" --remux --dji-join --channel-sync

# generic MP4/MOV（非 Sony/DJI）：仅 --remux --channel-sync 组合启用
python 1kt.py --input "D:\OtherCam" --output "D:\OtherCam_remux" --remux --channel-sync

# --no-metadata + 对齐（Sony/DJI：先对齐音频，再剥元数据/数据轨）
python 1kt.py --input "D:\SonyClips" --output "D:\Out" --remux --channel-sync --no-metadata
```

## 5. 已知行为与限制

- generic 分支**只在 `--remux --channel-sync` 组合启用**，`--remux` 单独
  不处理非 Sony/DJI 文件。
- DJI Action 的 AAC 2ch 音频通常不在对齐资格内（`not_eligible`）→
  channel-sync 自动 no-op，音频原样，容器照常重建；这是**正常终态**，不是
  失败。
- Sony/DJI 的 `--no-metadata` 校验降为容器/帧 + 音频流；generic 忽略
  `--no-metadata`，完整保留非音视频轨（XML 边车也按 media 类型复制：
  Sony/DJI 边车跳过、generic/unknown 边车保留）。
- `remux_summary.json` 新增 `channel_sync_statuses` 聚合
  （applied/already_aligned/not_eligible/measure_failed/...）。
- 长镜头支持仍是“恒定偏移 + 非恒定时时变后备”的既有能力；本版未改算法
  与阈值（`core/channel_sync` / `core/long_take` / `core/sync_estimate`）。
- remux 校验等级与全局 `--check` 完全一致，默认 `basic`；全片验收可使用
  `--check advanced`。
- Gyroflow 消费端校验：默认超时从 600 s 提高到 **3600 s**
  （`KTS_GYROFLOW_TIMEOUT` 可覆盖）；导出子进程以 **BELOW_NORMAL 优先级**
  运行，并**保留最后两个逻辑 CPU** 给系统/UI（`KTS_GYROFLOW_AFFINITY`、
  `KTS_GYROFLOW_PRIORITY` 可调），避免全片导出把整机 CPU 打满卡死。
  内存不是本机瓶颈；如需在批量场景跳过超大文件可设
  `KTS_GYROFLOW_MAX_BYTES`（默认 0 = 不跳过）。结构/载荷校验始终覆盖
  全文件，不依赖 Gyroflow 的通过。
- 容器创建时间已归一到源文件：`mvhd`/`tkhd`/`mdhd` 的
  creation/modification time 从源复制，不再写 mux 时刻；同一输入的两次
  remux 现在输出**整文件 SHA256 一致**（C1305 全片已实测）。
- DJI 单文件（无 `--dji-join`）按普通单文件处理：自动识别 → 无损容器
  重建；`--dji-join` 只是分段连接的可选前置步骤。

## 6. 明确未变更（边界）

- `--check` 三档语义、`--jobs` 调度语义、`--audio-plan` 与 `--channel-sync`
  互斥、`--dji-join` 渐进 staging 与清理策略；
- 编码器参数、档位 JSON、缩放/输出格式策略；
- channel-sync 算法与阈值、long-take 时变路径；
- `place_final` 的 MOV→MP4 单趟容器转换（既有的产物落盘步骤，不属于本次
  弃用的“多趟元数据恢复链”）。

## 7. 验证状态（2026-11-25 验收记录）

- [x] **(a) 120s 机制夹具矩阵**：6/6 PASS（`applied_real` long_take
      time_varying、`applied_known` 恒定 applied、`aligned` already_aligned、
      `nometa` + `nometa_aligned`、generic）。全部 4×mono PCM24 Sony XAVC +
      完整元数据；`fast_restore` in-place、音频 sample entry/时长修复、
      `--no-metadata` 无数据轨、generic 忽略 `--no-metadata` 且保留 XML 边车。
- [x] **(b) C1305/C1306 全片长镜头漂移回归**：
  - C1305（80.1 min / 49.8 GiB）：rc=0，1134 s，输出 53,451,042,261 B；
    `channel_sync=applied`、`long_take.path=time_varying`（CH3/CH4
    non_constant，rounds=2）；`fast_restore` in-place（mdat 未重写）；
  - C1306（69.4 min / 43.1 GiB）：rc=0，924 s，输出 46,306,190,276 B；
    同样 time_varying；
  - 两次独立校验均 **21/21 PASS**：结构 45 PRESERVED / 0 MODIFIED /
    0 MISSING、`compare(advanced)` 复算一致、视频与 rtmd payload streamhash
    与源一致、时长完全一致、音频条目一致；证据
    `work/v0924_notes/full_verify_C1305.json` / `_C1306.json`。
  - 已知限制：全片 Gyroflow 导出在既有 600 s 上限处超时（服务记 FAIL 但
    不阻断结构校验与交付）；见 §5。
- [x] **(c) selftest 回归**：unit **1155 PASS / 2 FAIL**（均为本机缺真实
      Sony 语料的既有环境项）；toolchain **1184 PASS / 3 FAIL**（+ DJI Action
      样本缺失）；hardware C 段 26/26、dji_join 23/23、audio_sync_p4 审计
      64/64 + 187/187。全量 L3 与 run_e2e 受 `testsets/`、E: 语料缺失限制，
      在连续长跑中记录为环境性 FAIL/SKIP（不伪造 PASS）。
  - 连续长跑（15:03–22:08）：16 次 full 全部 **1424 PASS / 12 FAIL**、
    失败集合逐次完全一致（全为上述环境项）；15 次 remux 矩阵全部 rc=0；
    15 次 unit 全部 1155/2；5 次真实 Sony 2ch 批量 remux 全部 rc=0。
    证据：`work/v0924_notes/continuous/continuous_summary.jsonl`。
- [x] **(d) DJI 20261115 真实分段组**：`--remux --dji-join --channel-sync
      --jobs 2`，211 秒级 rc=0；`channel_sync=not_eligible`（AAC 2ch）→
      no-op、audio_replaced=false；DJI 重建结构 15/0/0，Gyroflow consumer
      PASS；staging 成功后移除；验收脚本 10/10 PASS。
- [x] **(e) Sony 2ch remux / 编码路径 smoke**：C1760 x265、NVENC、
      remux（含 `--remux --channel-sync` not_eligible no-op）全部 rc=0；
      `--dry-run`、`--experimental-multihw --dry-run`、`--repair` 入口、
      `scripts/*` 均通过。
- [x] **确定性**：新增 `preservation/creation_times.py`，把源文件的
      mvhd/tkhd/mdhd creation/modification time 写回 remux 输出。短夹具
      （C1306 60:180）两次运行输出**整文件 SHA256 完全一致**；C1305 全片
      两次运行（advanced + basic）的整文件 SHA256 见 §7 更新/验收记录。
- [x] 文档迁移：本文件、`README.md`/`README.zh-CN.md`、`docs/dji-segments.md`、
      `docs/design/architecture.md`、`docs/design/channel_sync_p1.md`、
      `docs/audio_plan.md` 等已完成。

### 7.1 补充（2026-11-25 晚）

- **Gyroflow 超时与 CPU 保护**：`preservation/gyroflow.py` 默认 `timeout`
  600 → **3600 s**（`KTS_GYROFLOW_TIMEOUT` 覆盖）；全片导出会把所有逻辑
  CPU 打满并让整机卡死，因此子进程改为 **BELOW_NORMAL 优先级**并默认
  **保留最后 2 个逻辑 CPU**（`KTS_GYROFLOW_AFFINITY` 可指定掩码）；内存
  实测不是瓶颈。批量场景可用 `KTS_GYROFLOW_MAX_BYTES` 跳过超大文件的
  消费者校验（默认 0 = 不跳过），结构/载荷校验始终覆盖全文件。
- **确定性归一**：新增 `preservation/creation_times.py`；remux（Sony/DJI/generic）
  与编码 fast-restore 路径均在落盘前把源 `mvhd/tkhd/mdhd` 时间写回输出，
  同输入输出可做到整文件字节一致；DJI 连接 staging 的时间取自分段首段源文件。
- **用户确认项**：`--check` 全部与全局一致、默认 `basic`；`--keep-work` 保持
  现状；`--remux` 自动识别 DJI 单文件并按普通文件处理；generic 非标准源
  sample entry 采用“输出与源逐字节一致 + WARNING”契约；全片验收大产物不再
  保留（证据 JSON/report 保留）。
- **发布包**：dev build（dirty tree）已构建并验证 64/65（唯一 FAIL 为
  dirty=true 的预期项），解压包 CLI/remux/scripts 均通过；正式发布需
  commit + tag 后重建。

### 7.2 运行稳定性与交互修复（2026-11-27）

- **CLI help 重排（全英文）**：`--help` 只显示常用选项与 7 条常用示例，
  `--help-all` 显示按工作流分组的完整参考（Core / 输出格式与缩放 /
  音频对齐 / 元数据与容器 / DJI / 调度校验日志 / 修复 / 工具路径 / Help）；
  两套视图都从同一套 argparse action 渲染，全部 58 个选项在完整参考中
  可见。

- **Ctrl+C 真正可停止**：旧实现在 `run_ffmpeg` / `run_hw_encoder` 里捕获
  `KeyboardInterrupt` 后当成失败返回，批处理继续跑下一个文件；硬件批处理
  `ThreadPoolExecutor` 退出时还会 `shutdown(wait=True)` 等待在跑的编码。
  现在：
  - 子进程统一注册到 `core/cancel.py`，`request_stop()` 立即 kill 所有
    已注册的 ffmpeg/NVEncC/QSVEncC；
  - `CancelableThreadPoolExecutor` 在 Ctrl+C 时不等待 worker；
  - `1kt.py` 安装 **Windows console control handler**（独立线程），即使主线程
    阻塞在池/管道里也能立即清理并 `os._exit(130)`；Ctrl+Break 也按
    Ctrl+C 处理；
  - 实测：真实 NVENC 编码进行中模拟控制台 Ctrl+C，**<0.5 s 退出
    rc=130，无残留 NVEncC/ffmpeg 进程**；完整 selftest 1424 PASS /
    12 FAIL（全部为 testsets/E: 语料缺失环境项，与基线一致）。
- **进度看板自动滚动 + 编码进度**：文件列表不再固定显示前 20 行；窗口以
  第一个未完成文件为锚点自动滚动，显示“文件窗口 X-Y / N（自动跟随当前
  进行中文件）”。新增两列：
  - `PROGRESS`：`xxxxx / xxxxx frames`（软件路径 fps 由 elapsed 推导）；
  - `SPEED`：`xx.x fps`（编码器上报的实时 fps）；
  完成行的进度会补到 total；队列几百个文件时后面的文件会随进度出现。
- **`--no-metadata` 尽量硬解**：Sony XAVC 保留元数据时仍按既有安全策略用
  `--avsw`（硬件读端丢 leading frames）；`--no-metadata` 时不再受 metadata
  帧对齐约束，路由改为**优先 `--avhw`**，并做一次 1:1 帧数对比：
  - 帧数一致 → 正常硬件解码；
  - 帧数不一致 → **只打 WARNING 并接受硬件产物**（已知 HEVC 少 3 帧、
    AVC 少 2 帧），不再回退 `--avsw`，以换取硬件解码效率。metadata 完整性
    在 `--no-metadata` 下本来就不是交付要求。
  - 实测：C1792（HEVC 422/10，3390 帧）avhw 3387 帧、C1839（540 帧）
    avhw 537 帧，均 rc=0、`decode_reader=avhw`、`software_fallback=False`，
    仅输出 WARNING；双文件耗时 183 s（旧回退策略约 330 s）。

### 7.3 硬件色度/位深转换（2026-11-27）

> 详细方法与原始数据见 [testing/v0.9.24-speed-benchmark.md](testing/v0.9.24-speed-benchmark.md)。


- `x265` / `svtav1` 软件编码路径的 decode plan 现在接收**编码器目标格式**
  （`plan_decode(out_chroma, out_depth)`）。当需要 10-bit→8-bit 或
  4:2:0/4:2:2/4:4:4 之间的转换时，优先在 GPU 表面内用
  `scale_cuda`（NVIDIA）或 `vpp_qsv`（Intel）完成，再 `hwdownload`，
  避免下载后由 FFmpeg swscale 在 CPU 上转换。
- 实测 x265 + 4:2:0/10 源 + `--output-depth 8`：DECODE_ROUTE 为
  `HW substrate=ffmpeg_hw hevc_cuvid cuda -> yuv420p (via scale)`，
  转换链为 `scale_cuda=format=nv12,hwdownload,format=nv12,format=yuv420p`；
  产物 `pix_fmt=yuv420p`，rc=0。
- 已知限制：4:2:2 10-bit 源在 FFmpeg 硬解路径上，CUDA 读端表面
  (`p216le`) 不被 `scale_cuda` 支持、QSV 无法分配 4:2:2 表面，因此
  `x265`/`svtav1` 路径仍会软解（日志会给出明确原因）；NVENC 路径使用
  NVEncC 自己的 `--avhw` 读端，其 output-csp/output-depth 转换由 NVEncC
  在 CUDA 表面内完成，本项目不再插入额外的 CPU 转换。
- 带 resize 且需要格式转换时，先做 GPU 格式转换，再做 CPU resize（避免
  让 scale_cuda 同时承担不允许的表面输出）。
- **A/B 基准环境变量**（仅供测试）：`KTS_HWDECODE_POLICY=off` 强制
  NVEncC/QSVEncC 软件解码；`KTS_FFMPEG_HWDECODE=off` 强制 FFmpeg 路径
  软件解码/转换。
- 实测速度（4K）：解码+色度/位深转换微基准 16.0 s（HW）vs 33.7 s（SW）
  → **2.1×**；NVENC **FAST** 档端到端 74.8 s（HW）vs 102.5 s（SW）
  → **1.37×**；x265 420/10→420/8 fast 72.6 vs 76.7 s（+6%）；
  NVENC **SMALL** 档 157.2 vs 162.1 s（+3%，被 quality/uhq/2pass-full
  编码预设主导）。结论：硬解/硬转换收益在 FAST 及更快档位最明显；
  SMALL 这种高质量预设下编码器本身是瓶颈。

### 7.4 watchfolder 重设计（2026-11-28）

`scripts/watchfolder.py` 从“每 interval 秒把整个输入目录重跑一遍”的裸循环
重写为无人值守投放目录驱动：

- **单份 external JSON 配置**（`configs/watchfolder.json` 示例）：`input`/
  `output` 必填；其余字段默认 `encoder=nvenc`、`preset=hq`、`mode=encode|remux`、
  `interval_seconds=60`、`settle_seconds=10`、`processed_dir`/`failed_dir`/
  `staging_dir`/`state_file`/`log_file`、`extra_args`、`headless`、
  `single_instance`；相对路径按配置文件所在目录解析；未知 key 直接报配置错误。
- **稳定性检测**：每文件 `(size, mtime)` 连续 `settle_seconds` 不变才就绪；
  就绪文件按相对路径硬链接/复制到 per-pass staging，1kt 只处理本轮 staging，
  不再全目录重复扫描。
- **归属明确**：成功源文件移到 `processed/`，失败移到 `failed/`（按相对路径、
  永不覆盖）；失败不自动重试；中断/无法证明结果的源留在 `input` 下一轮再试。
- **两种模式**：`encode`（默认）与 `remux`（固定传 `--remux --channel-sync`）。
- 单实例锁、日志文件、`--once`/`--dry-run`、Ctrl+C 子进程清理。
- 测试：`tests/watchfolder/test_watchfolder.py` **101/101 PASS**（含真实 1kt
  encode/remux、不稳定文件、损坏文件转 failed、collision、restart/state、
  stale staging/lock、config matrix、dry-run、锁、Ctrl+C）；并作为
  `watchfolder (standalone suite)` 接入 full selftest。
- 文档：`docs/watchfolder.md`；`start.bat` 改为读取
  `configs\watchfolder.json`；README 增加 Watch folder 段。

### 7.5 自动化回归补强（2026-11-28）

> 完整测试过程、证据索引与剩余缺口见 [testing/v0.9.24-verification-report.md](testing/v0.9.24-verification-report.md)。


- 新增 `tests/selftest/suites/v0924_followups.py`（49 checks，约 2 s）覆盖：
  - `--help` / `--help-all` 双视图（rc、常用选项、全部 60 个长选项、示例、全英文）；
  - dashboard 状态 JSON（frames/total_frames/fps）+ auto-scroll/progress/speed 渲染；
  - Ctrl+C 原语（进程注册 kill、`CancelableThreadPoolExecutor` 不等待 worker）；
  - Sony 解码策略（保留元数据→avsw、`--no-metadata`→avhw、非 Sony→avhw、off→sw）；
  - 硬件格式转换规划（GPU `scale_cuda` 链、不允许纯 CPU 下载）；
  - creation_times 归一（mvhd/tkhd/mdhd 复制 + 幂等）；
  - Gyroflow 资源保护（内存门、timeout、priority/affinity）。
- `watchfolder (standalone suite)` 接入 full selftest（101 checks，约 30 s）。
- `tests/regression/t10_plumbing.py` 已更新到 config-based watchfolder 契约，rc=0。
- full selftest 最新结果：**1474 PASS / 12 FAIL**（旧 1424 + 新增 49 + watchfolder 1；
  12 条全部为 testsets/E: 语料缺失环境项，无代码失败）。
- P0 全片回归：C1305/C1306 各两次 `--remux --channel-sync --check basic`，
  verify **21/21**，两次整文件 SHA256 一致（C1305 `281adb…de87`、
  C1306 `1dd49c…2dee`），creation_times 归一后确定性成立。

- **P0 执行结果**（2026-11-28）：
  - full selftest 1474/12（1424 旧 + 49 follow-ups + watchfolder 1；12 全为环境项）；
  - C1305/C1306 全片 `--remux --channel-sync --check basic` 各两次：verify 均 21/21，
    两次整文件 SHA256 一致（C1305 `281adb…de87`、C1306 `1dd49c…2dee`）；
  - 10 文件真实批次（用户参数）：rc=0、19.7 min、10/10 输出、失败 0；
  - watchfolder 真实 start.bat 投放：processed 2 / failed 1 / rc=0；
  - dev 包（dirty）verify 64/65（唯一失败=dirty=true，预期）；解压包 help/remux/
    watchfolder smoke 全通过；**官方发布包待 clean commit/tag 后构建**。

> 2026-11-28 长测（完整批次/速度矩阵/advanced Gyroflow）见 [testing/v0.9.24-longtest-20261128.md](testing/v0.9.24-longtest-20261128.md)。

### 7.6 GPU 对齐回归（2026-11-30）

- C1305/C1306 basic 均与期望 SHA 一致；
- GPU residual exact：C1305 5/5、C1306 4/4 重复一致；默认启用后 basic
  C1305 2/2、C1306 2/2 一致；
- C1305 advanced：rc=0，45/0/0，Gyroflow PASS，SHA `281ADB…DE87`；
- 相关证据与设计说明见 [v0.9.24-gpu-align-optimization.md](testing/v0.9.24-gpu-align-optimization.md)
  和 [gpu_pipeline_v2_progress.md](design/gpu_pipeline_v2_progress.md)。

## 8. 升级提示

1. 把脚本/批处理里的 `--channel-sync-transparent` 改为
   `--remux --channel-sync`（remux 默认会重建容器，不再有源文件字节拷贝）。
2. 若此前依赖“透明模式 + `--audio-plan`（计划接管）”，改为编码路径
   `--encoder … --audio-plan …`；`--remux --audio-plan` 会被明确拒绝。
3. 若此前依赖“全对齐时输出与源 SHA256 相同”的断言，改看 channel-sync
   报告终态（`already_aligned`）与容器/音频校验。
4. DJI 用户：`--remux` 现在无需 `--dji-join` 也会重建未分组单文件；分段
   录制仍建议 `--remux --dji-join`（先无损连接）。
5. `--check full` 的 PSNR/SSIM 仍为 `SKIPPED_NOT_APPLICABLE`（视频是 stream
   copy），不是失败。
6. 仓库布局：配置 JSON 在 `configs/`、辅助脚本在 `scripts/`、release 日志在
   `release/logs/`；把脚本/批处理里的根路径命令改成 `scripts/...`，配置
   路径改成 `configs/...`（`resolve` 对旧根路径配置仍兼容）。
