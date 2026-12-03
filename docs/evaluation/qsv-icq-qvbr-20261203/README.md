# QSV HEVC：ICQ vs QVBR 对比报告

## 1. 测试范围

- 编码器：QSVEncC 8.26，Intel Arc 140T
- 编码：HEVC 10-bit，4:2:0 输出，固定 HQ 基础参数
- 对比：
  - ICQ：18 / 21 / 24 / 27
  - QVBR：`qvbr-quality=18`，target 由每个 ICQ 的实际码率生成
- 质量：VMAF / PSNR / SSIM，1280 宽
- 素材：17 个 20 s 片段，覆盖 DJI 夜间/白天/混合、rec709 固定机位、手持、活动低光、夜间高 ISO
- 不含 LOG / HDR

## 2. 有效数据

```text
编码结果        204 条
有效质量数据    204 条
片段             17
可做同码率匹配   49 个 ICQ 点
```

ICQ18 的高码率点多数超出 QVBR 可达范围，未纳入同码率匹配。

## 3. 同码率质量结论

以 VMAF 对 QVBR 曲线插值到 ICQ 实际码率：

| 类别 | 匹配点数 | QVBR − ICQ VMAF | ICQ 胜出 |
|---|---:|---:|---:|
| DJI 白天 | 6 | **-0.209** | 6/6 |
| DJI 夜间 | 6 | **-0.072** | 3/6 |
| DJI 混合 | 12 | **-0.014** | 6/12 |
| rec709 固定机位 | 8 | **-0.121** | 7/8 |
| rec709 手持/稳定器 | 5 | **-0.281** | 5/5 |
| rec709 活动低光 | 6 | **-0.023** | 3/6 |
| 夜间高 ISO | 6 | **-0.096** | 4/6 |
| **总体** | **49** | **-0.101** | **34/49** |

> 负值 = 同码率下 QVBR 的 VMAF 低于 ICQ。

总体：

```text
VMAF 差（QVBR - ICQ）：均值 -0.101，中位数 -0.053
PSNR 差：均值 -0.045 dB
SSIM 差：均值 -0.0003
QVBR 胜出：15/49
```

结论：**同码率下 ICQ 略优，但差距不大**。  
在 DJI 混合、活动低光、DJI 夜间部分片段上，QVBR 可以追平甚至小幅胜出；在 DJI 白天、手持和固定机位素材上，ICQ 优势更明显。

## 4. 按 ICQ 质量点

| ICQ | 匹配点数 | QVBR − ICQ VMAF | QVBR 胜出 |
|---:|---:|---:|---:|
| 21 | 15 | **-0.041** | 6/15 |
| 24 | 17 | **-0.113** | 4/17 |
| 27 | 17 | **-0.142** | 5/17 |

ICQ 优势在**较低码率/较高 ICQ 数值**时更明显。

## 5. 速度

| 模式 | 平均编码 fps | 中位数 fps |
|---|---:|---:|
| ICQ | 47.77 | 48.22 |
| QVBR | 47.70 | 48.09 |

两者速度基本相同，没有可测出的模式差异。

## 6. QVBR 目标码率命中情况

```text
QVBR actual / target：均值 0.787，中位数 0.836
```

QVBR 在本测试中普遍**低于目标码率**，高 target 点更明显。  
因此本报告用 QVBR 实际码率曲线做插值，而不是直接比较目标值。

## 7. 结论

1. **同码率下 ICQ 整体略优**：平均 +0.10 VMAF 左右。
2. **QVBR 并非全面更差**：15/49 个匹配点胜出，混合类和低光类接近持平。
3. **QVBR 的强项不是画质，而是码率目标控制**；但本测试里实际码率明显低于 target，需要额外校准。
4. **速度无差异**。
5. 如果目标是归档画质：**继续用 ICQ**。
6. 如果必须控制体积/码率：可以评估 QVBR，但需要先解决 target 偏低和高质量段达不到的问题。

## 8. 限制

- 每类 2–4 个 20 s 片段，样本量有限；
- VMAF 为 1280 宽，未做 native 复验；
- QVBR 固定 `qvbr-quality=18`，未做质量参数扫描；
- 不含 LOG/HDR/1080p；
- 未重复测速，速度只反映单次编码。

## 9. 数据位置

本目录内：

```text
results.csv
analysis.json
charts/
method/run_compare.py
method/plot_charts.py
```

原始输出与逐次质量日志未入库；完整测试环境由 `method/run_compare.py` 复现。

## 10. 图表

### 10.1 各类别代表片段的率-质量曲线

![rate-quality](charts/01_rate_quality_curves.png)

### 10.2 同码率散点：多数点在 QVBR=ICQ 对角线下方

![matched-scatter](charts/02_matched_scatter.png)

### 10.3 分类别 VMAF 差

![category-delta](charts/03_category_delta.png)

### 10.4 按 ICQ 质量点的 VMAF 差

![qualitypoint-delta](charts/04_qualitypoint_delta.png)

### 10.5 速度与 QVBR 目标命中

![speed-target](charts/05_speed_and_target.png)

### 10.6 VMAF 差分布

![delta-distribution](charts/06_delta_distribution.png)

