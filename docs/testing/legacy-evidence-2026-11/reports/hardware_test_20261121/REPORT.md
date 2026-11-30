# 2026-11-21 硬件路径测试报告

> 范围：NVENC / QSV 硬件编码路径；x265 软件路径暂停未跑。  
> 配置：NVENC +2、x265 +2；QSV 沿用 11-18 ICQ。  
> 显卡：RTX 5070 Laptop 已恢复，NVEncC `--check-features` 正常。

## 1. 测试项

| 项 | 结果 |
|---|---|
| 硬件对齐矩阵（NVENC/QSV × 3 源） | **6/6 PASS** |
| HDR 硬件回归（NVENC/QSV HEVC+AV1） | **8/8 PASS**，全部保留 `arib-std-b67/bt2020` |
| v0.9.16 包硬件冒烟 | 全部符合预期（见 §4） |
| 全硬件 4K 矩阵 | **112 输出 / 16 cells，全 rc=0** |

## 2. 全硬件矩阵（+2）

7 条 30 s 片段，4 硬件编码器 × UHQ/HQ/SMALL/FAST = 112 输出，全部 rc=0。

### 2.1 与 11-19 原值对比（同 7 片段平均）

| 编码器/挡位 | 码率变化 | VMAF 变化 |
|---|---:|---:|
| NVENC HEVC UHQ | 43.2→37.8 Mbps（-12.6%） | -0.030 |
| NVENC HEVC HQ | 30.2→26.3 Mbps（-12.9%） | -0.033 |
| NVENC HEVC SMALL | 15.6→13.8 Mbps（-11.2%） | -0.010 |
| NVENC HEVC FAST | 23.9→20.8 Mbps（-13.2%） | -0.014 |
| NVENC AV1 UHQ | 42.2→36.6 Mbps（-13.4%） | -0.021 |
| NVENC AV1 HQ | 35.2→27.5 Mbps（-21.8%） | -0.089 |
| NVENC AV1 SMALL | 13.5→10.4 Mbps（-22.8%） | -0.133 |
| NVENC AV1 FAST | 23.3→18.0 Mbps（-22.7%） | -0.101 |
| QSV HEVC 四挡 | 基本不变（≤0.4%） | +0.002 |
| QSV AV1 四挡 | 0% | 0 |

**结论：+2 在 NVENC 上稳定降码率 11–23%，VMAF 损失 0.01–0.13；QSV 未改参数，结果稳定复现。**

### 2.2 撞墙关键案例

| 编码器/挡位 | 片段 | 码率 | mean/cap | p95 cap | 判定 |
|---|---|---|---:|---:|---|
| NVENC HEVC FAST | Action4 昼 | 40.6→30.3 | 91→**68%** | 106→**80%** | ✅ 撞墙解决 |
| NVENC HEVC HQ | Action4 昼 | 49.1→37.0 | 88→**66%** | 103→**78%** | ✅ 撞墙解决 |
| NVENC HEVC SMALL | Action4 昼 | 30.1→22.7 | 90→**67%** | 107→**83%** | ✅ 撞墙解决 |
| NVENC AV1 HQ | 室内噪点 | 41.8→32.3 | 92→**72%** | 104→**81%** | ✅ 明显缓解 |
| **NVENC HEVC UHQ** | **室内噪点** | 45.0→44.7 | **100→99%** | 103→104% | ❌ 仍撞墙 |
| **NVENC AV1 UHQ** | **室内噪点** | 45.4→45.4 | **100→100%** | 120→121% | ❌ 仍撞墙 |
| NVENC HEVC UHQ | 舞团夜 | 63.6→56.5 | 98→87% | 104→101% | 明显缓解 |
| NVENC AV1 UHQ | 舞团夜 | 64.5→61.2 | 99→94% | 125→116% | 缓解但 p95 仍高 |

## 3. HDR / 对齐

- HDR：NVENC HEVC / QSV HEVC / NVENC AV1 / QSV AV1 各 2 源 = **8/8 输出**，全部 `arib-std-b67 / bt2020`；
- 硬件对齐：NVENC 8-bit→10-bit、4:2:2→4:2:2；QSV 8-bit→10-bit、4:2:2 因本机 caps `422=False` 降 4:2:0/10；**6/6 PASS**。

## 4. v0.9.16 包硬件冒烟

| 测试 | 结果 |
|---|---|
| NVENC 8-bit 源 | `yuv420p10le` ✅ |
| QSV 8-bit 源 | `yuv420p10le` ✅ |
| NVENC 4:2:2 源 | `yuv422p10le` ✅ |
| QSV 4:2:2 源（caps 422=False） | `yuv420p10le` ✅ |
| NVENC `--output-depth 8` | `yuv420p` ✅ |

## 5. 结论

1. +2 生产配置在完整硬件矩阵上验证通过：**所有 112 个输出 rc=0，码率与 VMAF 变化符合 q2 预期**；
2. Action4 昼的 NVENC 撞墙已基本解决；
3. **室内噪点 NVENC HEVC/AV1 UHQ 仍被 cap 钉住**，+2 不能解决，需 +3/+4 或提高 cap；
4. QSV 完全未改参数，结果稳定；
5. x265 软件路径与软件对齐/包冒烟未在本轮完成（用户要求只跑硬件路径）。

## 6. 文件

- 硬件输出/指标：`work/hw4k_matrix_20261121_hw/`（112 输出，`REPORT.md`、`metrics.csv`、`rc_wall.txt`）
- 硬件对齐：`work/alignment_matrix_hw_20261121/matrix.json`
- HDR：`work/hdr_vfr_rerun_20261121/`
- 包冒烟：`work/pkg_smoke_hw_20261121/`
- 最新包：`K:\1KeyTranscoder-v0.9.16-win64-selfcontained.zip`
- x265 暂停记录：`work/longtest_20261120_final/PAUSED.md`
