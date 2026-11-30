# 2026-11-20/21 测试运行 PAUSED

- 停止时间：2026-11-21 00:01（用户要求暂停）
- 测试进程：已全部停止
- 未删除任何文件；输出保留在原目录

## 已完成

| 项 | 结果 |
|---|---|
| 对齐矩阵（更新后预期） | QSV/QSV-AV1/x265/SVT 共 **12/12 PASS**；NVENC/NVENC-AV1 因 CUDA 不可用失败 |
| v0.9.16 包冒烟（x265） | 默认 8-bit 源 → `yuv420p10le`；手动 `--output-depth 8 --output-chroma 420` → `yuv420p`，均 rc=0 |
| HDR 非 NVENC 回归 | QSV/QSV-AV1/x265/SVT 共 **8/8 PASS**，全部保留 `arib-std-b67/bt2020` |
| QSV VFR 复测 | **3/3 PASS**，forcecfr 失败后自动回退 `--avsync vfr` |
| x265 +2 矩阵 | FAST：7/7 完成；HQ：已完成前 2 条，后续被暂停；SMALL：未开始 |

## 被阻断

**NVIDIA GPU 当前不可用**：

- `NVEncC64 --check-features` → `cuInit error:0x64 (CUDA_ERROR_NO_DEVICE)`
- `nvlddmkm` 服务 Stopped；NVIDIA PnP 设备状态 Unknown
- 当前权限无法启动驱动
- 因此 NVENC 相关项全部未完成：
  - 完整 NVENC HEVC/AV1 +2 矩阵
  - NVENC 对齐矩阵
  - NVENC 包冒烟
  - HDR 路径中的 NVENC 编码器

## 当前配置/包状态

- 生产配置：NVENC +2、x265 +2 已应用
- 最新包：`K:\1KeyTranscoder-v0.9.16-win64-selfcontained.zip`
- 包内版本：0.9.16
- 旧包与临时文件均在 `K:\_1kt_cleanup_review_20261120\`，未删除

## 续跑

1. 重启 Windows 恢复 NVIDIA GPU；
2. 先确认 `NVEncC64 --check-features` 不再报 `CUDA_ERROR_NO_DEVICE`；
3. 继续：
   - NVENC HEVC/AV1 ×4 挡 ×7 片段（56 输出）
   - NVENC 对齐矩阵
   - HDR 的 NVENC 部分
4. x265 续跑：清理/确认 `work/sw4k_matrix_20261120_final/runs/hq/x265` 中断产物后，从 state 续跑 HQ/SMALL。
