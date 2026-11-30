# 格式策略边界测试

| 源 | 编码器 | rc | 输出 pix_fmt | 结论 |
|---|---|---:|---|---|
| 4:4:4 / src_444_10bit | x265 | 0 | yuv444p10le | PASS |
| 4:4:4 / src_444_10bit | nvenc | 0 | yuv420p10le | PASS |
| 4:4:4 / src_444_10bit | qsv | 0 | yuv420p10le | PASS |
| 4:4:4 / src_444_10bit | nvenc-av1 | 0 | yuv420p10le | PASS |
| 4:4:4 / src_444_10bit | qsv-av1 | 0 | yuv420p10le | PASS |
| 4:4:4 / src_444_10bit | svtav1 | 0 | yuv420p10le | PASS |
| 4:2:2 / src_422_10bit | x265 | 0 | yuv422p10le | PASS |
| 4:2:2 / src_422_10bit | nvenc | 0 | yuv422p10le | PASS |
| 4:2:2 / src_422_10bit | qsv | 0 | yuv420p10le | PASS |
| 4:2:2 / src_422_10bit | nvenc-av1 | 0 | yuv420p10le | PASS |
| 4:2:2 / src_422_10bit | qsv-av1 | 0 | yuv420p10le | PASS |
| 4:2:2 / src_422_10bit | svtav1 | 0 | yuv420p10le | PASS |
| 12-bit / src_420_12bit | x265 | 0 | yuv420p10le | PASS |
| 12-bit / src_420_12bit | nvenc | 0 | yuv420p10le | PASS |
| 12-bit / src_420_12bit | qsv | 0 | yuv420p10le | PASS |
| 12-bit / src_420_12bit | nvenc-av1 | 0 | yuv420p10le | PASS |
| 12-bit / src_420_12bit | qsv-av1 | 0 | yuv420p10le | PASS |
| 12-bit / src_420_12bit | svtav1 | 0 | yuv420p10le | PASS |
| mono / src_mono_10bit | x265 | 1 | missing | CHECK |
| mono / src_mono_10bit | nvenc | 1 | missing | CHECK |
| mono / src_mono_10bit | qsv | 1 | missing | CHECK |
| mono / src_mono_10bit | nvenc-av1 | 1 | missing | CHECK |
| mono / src_mono_10bit | qsv-av1 | 1 | missing | CHECK |
| mono / src_mono_10bit | svtav1 | 0 | yuv420p10le | PASS |
| manual / src_420_12bit | x265 | 0 | yuv420p | PASS |
| manual / src_444_10bit | nvenc | 0 | yuv422p10le | PASS |
| manual / src_420_12bit | nvenc | 0 | yuv420p10le | PASS |
| manual / src_422_10bit | x265 | 0 | yuv422p12le | PASS |
| manual / src_444_10bit | qsv | 0 | yuv420p10le | CHECK |
