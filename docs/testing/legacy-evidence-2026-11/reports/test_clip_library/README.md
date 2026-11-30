# 测试素材片段库

本目录是后续长程评估任务的素材基础；现有 4K 评估矩阵的 15 条片段仍保留在
`work/hw4k_matrix/`，通过 `MANIFEST.json::references` 引用，不在此处重复拷贝。

## 新增素材

| id | 路径 | 内容 | 规格 |
|---|---|---|---|
| `indoor_static_noisy_20261117_30s` | `clips/indoor_static_noisy_20261117_30s.MP4` | 室内静态、较高噪点、普通 rec709 | 3840x2160 HEVC Main10 4:2:0, 59.94 fps, 1792 帧 / 29.896 s, ~45 Mbps |

- 来源（只读）：`F:\Pictures\2026\202611\20261117\20261117_C1652.MP4`
- 截取窗口：120–150 秒
- 音轨：无（视频-only 测试片段）
- 色彩：bt709 / bt709 / bt709 / tv（普通 rec709，无 HDR）
- SHA-256：`890064a8f95c716d254b45cbdbe33b79828477c79d8bc7e4091ee5e14464504a`

## 用途

- 噪点/静态室内场景下的编码器码控（ICQ/QVBR/CRF）、去噪/纹理保留、VMAF/PSNR 对比；
- 与 `work/hw4k_matrix/clips` 的 6 条主矩阵、`extra_clips` 的 9 条备用片段共同构成
  长程任务的素材池。

## 备注

- 源文件以只读方式访问；本目录中的 MP4 为无损 stream-copy 裁剪（video-only）。
- 若后续要加入“保留 Sony rtmd”的测试，应改从源文件裁剪并保留 rtmd track，
  而不是使用本视频-only 片段。
