# 1KeyTranscoder v0.9.24.2 发布说明（prerelease）

> 2026-12-03 · **状态：prerelease。** 本次包含 DJI staging 生命周期修复、
> 新增 `SMALLER` 档位、NVENC HEVC / x265 质量参数调整，以及 QSV
> ICQ vs QVBR 的完整评估归档。

## 1. DJI staging 默认清理

`--dji-join` 的默认行为改为“不遗留中间文件”：

- 正在编码的 group、上一组校验中的素材、异步预取的下一组仍按原逻辑保留；
- 成功/失败/异常退出后默认清理当前 staging；
- 启动时清理 PID 已不存在的旧 `.dji_join_work_*`；
- 仍可用 `--dji-join-keep-temp` 保留全部 staging 供排查。

修复前一次中断留下的旧 staging 可能长期占用数十 GB；本次同时处理了该问题。

## 2. 新增 SMALLER 档位

档位顺序：

```text
UHQ → HQ → SMALL → SMALLER → FAST
```

质量参数：

| 编码器 | SMALLER 质量值 |
|---|---:|
| NVENC HEVC | `qvbr = 30` |
| x265 HEVC | `crf = 27` |
| QSV HEVC | `icq = 24` |

其余参数沿用 SMALL；SMALLER 的 maxrate / VBV 约为 SMALL 的 70%。

其他后端（NVENC AV1、QSV AV1、QSV aligned、SVT-AV1、VCE）也补了
`SMALLER`，均克隆各自的 SMALL 参数。

## 3. 质量参数调整

NVENC HEVC `qvbr`：

```text
UHQ 22 / HQ 24 / SMALL 28 / SMALLER 30 / FAST 26
```

x265 HEVC `crf`：

```text
UHQ 21 / HQ 23 / SMALL 26 / SMALLER 27 / FAST 25
```

QSV HEVC `icq` 不变：

```text
UHQ 20 / HQ 21 / SMALL 23 / SMALLER 24 / FAST 22
```

## 4. QSV ICQ vs QVBR 评估

新增完整评估归档：

```text
docs/evaluation/qsv-icq-qvbr-20261203/
```

- 17 个 4K 片段、204 次编码；
- 同码率下 ICQ 平均高 **0.10 VMAF**；
- QVBR 在 15/49 个匹配点胜出，速度基本相同；
- QVBR 实际码率普遍低于 target；
- **决策：QSV 继续使用 ICQ，不切换 QVBR。**

## 5. 文档

- 新增 6 张图表与 PDF 报告；
- 更新 README 预设列表、CLI/帮助文本、架构文档；
- 归档 x265 离线矩阵分析与证据。

## 6. 验证

- unit + toolchain：**1197 PASS / 2 FAIL**（仅真实 Sony 语料环境项）；
- QSV ICQ vs QVBR：204/204 有效质量数据；
- release package verification：**65/65 PASS**；
- archive SHA256：`d46ed8dca9f8edd28270146f85cf0ac2ef0f435fb0d94b2495b891af6e650c91`。

## 7. 安装

下载 `1KeyTranscoder-v0.9.24.2-win64-selfcontained.zip`，解压后使用：

```powershell
python 1kt.py --input D:\footage --output D:\archive --preset hq
```

## 8. 已知限制

- 本版本不包含 LOG/HDR/1080p 的 QSV 评估；
- QSV ICQ 不执行 `--max-bitrate` / `--vbv-bufsize`；这两个值在 QSV ICQ 下不是硬上限；
- QVBR 暂不作为生产默认，需要另行校准目标码率。
