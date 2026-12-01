# 1KeyTranscoder v0.9.24.1 发布说明（prerelease patch）

> 2026-12-01 · **状态：prerelease patch。** 仅修复 v0.9.24 安装包中
> `--dji-join` 的启动崩溃，不改变编码/对齐/容器逻辑。

## 修复

- `production/dji_stage.py` 缺少 `import os`，导致带 DJI 分段分组的
  `--dji-join` 在 `prepare_staging()` 生成 staging 根路径时抛出：

  ```text
  NameError: name 'os' is not defined
  ```

- 已补上 `import os`；
- 新增 selftest 回归：模拟含分组计划，强制 `prepare_staging()` 走到
  `os.getpid()` 的 staging 根路径，防止该类打包遗漏再次出现。

## 验证

- unit：**1156 PASS / 2 FAIL**（仅真实语料环境项）；
- release package verification：待构建后记录（65/65 预期）；
- 该 patch 不涉及 channel-sync 算法、CUDA 对齐路径或容器恢复，不重跑
  C1305/C1306 长测。

## 安装

下载 `1KeyTranscoder-v0.9.24.1-win64-selfcontained.zip`，解压后使用
`python 1kt.py ...`。
