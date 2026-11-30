# 2026-11-22 完整测试状态

- 电源：高性能、AC 不休眠、keep-awake
- L3 full：1399 PASS / 12 FAIL（全部为 testsets 缺失）
- 全对齐：18/18 PASS
- 外录 11 成品：审计 0 异常（源目录已不存在，使用 preprobe 源元数据）
- 多任务日志/dashboard：3 tasks，started/elapsed 正确，无 nvencc.log 残留
- 失败路径：失败时保留 .1ktwork/.../encode.nvencc.log，输出目录无原始日志
- 最新硬件矩阵：启动（112 输出）
