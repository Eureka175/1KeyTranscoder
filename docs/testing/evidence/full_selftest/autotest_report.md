# 1KeyTranscoder 全量自动化测试报告

- 深度: full | 生成: 2026-11-28 01:56:16 | 耗时: 1344.1s
- 汇总: **1474 PASS / 12 FAIL**

| 级别 | 用例 | 状态 | 详情 |
|---|---|---|---|
| unit | color.ColorInfo.is_set 空 | PASS |  |
| unit | color.ColorInfo.is_set bt709 | PASS |  |
| unit | color.UNSET 语义 | PASS |  |
| unit | color.PRIMARIES 别名 | PASS |  |
| unit | color.TRANSFER HLG/PQ | PASS |  |
| unit | color.MATRIX 别名 | PASS |  |
| unit | color.RANGE | PASS |  |
| unit | hw.color_flag_args SDR | PASS | args=['--colorprim', 'bt709', '--transfer', 'bt709', '--colormatrix', 'bt709', '--colorrange', 'tv'] |
| unit | hw.color_flag_args HLG | PASS |  |
| unit | hw.color_flag_args HDR10 mdcv/clli | PASS | args=['--colorprim', 'bt2020', '--transfer', 'smpte2084', '--colormatrix', 'bt2020nc', '--colorrange', 'tv', '--master-d |
| unit | hw.color_flag_args 无信号不写 | PASS | args=[] |
| unit | hw.color_flag_args 白名单门控 | PASS | args=['--colorprim', 'bt709'] notes=['--transfer not advertised by tool; skipped', '--colormatrix not advertised by tool |
| unit | caps.nvenc hevc 解析 | PASS | hevc=CodecCaps(bit10=True, csp_422=True, csp_444=True, bit10_422=True) |
| unit | caps.nvenc h264 解析 | PASS | h264=CodecCaps(bit10=True, csp_422=True, csp_444=False, bit10_422=True) |
| unit | caps.nvenc 无422时 csp_422=False | PASS | plain=CodecCaps(bit10=True, csp_422=False, csp_444=True, bit10_422=False) |
| unit | caps.qsv hevc 10bit | PASS | qsv={'hevc': CodecCaps(bit10=True, csp_422=False, csp_444=False, bit10_422=False), 'av1': CodecCaps(bit10=True, csp_422= |
| unit | caps.supports 422/10 | PASS |  |
| unit | caps.supports 422/8 (caps 含 8bit422) | PASS |  |
| unit | caps.supports 444 | PASS |  |
| unit | caps.supports 420/10 | PASS |  |
| unit | caps.CONSERVATIVE 8bit420 地板 | PASS |  |
| unit | caps.ladder 422/10 | PASS | ladder=[('4:2:2', 10), ('4:2:0', 10), ('4:2:0', 8)] |
| unit | caps.ladder 420/10 | PASS |  |
| unit | hw.plan nvenc 422/10 保真 | PASS |  |
| unit | hw.plan qsv 422/10 跟随能力（不再强制 420） | PASS |  |
| unit | hw.plan qsv 422/10 无能力时降级 420 | PASS |  |
| unit | hw.plan 420/10 支持 | PASS |  |
| unit | hw.plan 420/10 不支持降级 | PASS |  |
| unit | hw.classify environment | PASS |  |
| unit | hw.classify reader | PASS |  |
| unit | hw.classify format | PASS |  |
| unit | hw.build_flag_args | PASS | args=['--aq', '--bframes', '5', '--qp-init', '1:2'] |
| unit | hw.build_flag_args 白名单跳过 | PASS | skipped=['aq'] |
| unit | probe.ratio 30000/1001 | PASS |  |
| unit | probe.ratio 0/0 | PASS |  |
| unit | probe.depth p010le | PASS |  |
| unit | probe.depth raw 优先 | PASS |  |
| unit | probe.chroma 422/420/444 | PASS |  |
| unit | probe.side_data mdcv/clli | PASS | md=G(13250,34500)B(7500,3000)R(34000,16000)WP(15635,16450)L(1000,1) cll=1000,400 |
| unit | paths.discover 递归+扩展名 | PASS | found=[WindowsPath('C:/Users/吴汶睿/AppData/Local/Temp/tmp9tq7b1g6/a.MP4'), WindowsPath('C:/Users/吴汶睿/AppData/Local/Temp/tm |
| unit | paths.output_path_for | PASS | out=F:\out\dir\file.MP4 |
| unit | paths.job_id 稳定 | PASS |  |
| unit | container.final_suffix 跟随输入 | PASS | got={'a.mov': '.MOV', 'a.MOV': '.MOV', 'A.Mov': '.MOV', 'a.mp4': '.MP4', 'a.MP4': '.MP4', 'a.mkv': '.MP4', 'a.ts': '.MP4 |
| unit | container.output_path MOV 输入 -> MOV 输出 | PASS | out=F:\out\sub\clip.MOV |
| unit | container.output_path MP4 输入 -> MP4 输出 | PASS | out=F:\out\sub\clip.MP4 |
| unit | container.output_path 多 preset 目录保留 | PASS | out=F:\out\HQ\clip.MOV |
| unit | container.hw 中间体容器 MOV (非 AV1) | PASS | HW_VIDEO_CONTAINER='mov' hevc='mov' |
| unit | container.hw AV1 中间体必须是 MP4 | PASS | av1='mp4' |
| unit | container.remux 表只含 ISOBMFF 容器 | PASS | table={'.mov': '.MOV', '.mp4': '.MP4', '.m4v': '.M4V'} |
| unit | container.isobmf 判定 (ftyp / 非 ISOBMFF / 空文件) | PASS | mov=isobmf mkv=other empty=other |
| unit | clf HIGH | PASS |  |
| unit | clf LOW | PASS |  |
| unit | clf NORMAL | PASS |  |
| unit | clf INTRA_LIKE | PASS |  |
| unit | scaling.ceil FR*3 | PASS |  |
| unit | scaling.ceil cap | PASS |  |
| unit | scaling.factors 4K60 参考 | PASS |  |
| unit | gpac.parse_info movie ts | PASS |  |
| unit | gpac.parse_info dji specs | PASS | specs={'video_id': 1, 'audio_ids': [2], 'data_ids': [(3, 'djmd'), (7, 'tmcd')]} |
| unit | gpac.parse_info 时长解析 | PASS | t={'number': 3, 'id': 3, 'timescale': 30000, 'handler': 'meta', 'entry': 'djmd', 'sample_count': 105, 'media_duration_ms |
| unit | dji.parsed_facts | PASS | facts={'detected_source': 'DJI OsmoAction4', 'has_lens_profile': True, 'has_accurate_timestamps': True, 'readout_ms': 21 |
| unit | dji.cam_summary | PASS |  |
| unit | dji.quat_close 容差 | PASS |  |
| unit | integrity.geometry yuv420p10le | PASS | got=(4147200, 1036800, 2) want=(4147200, 1036800, 2) |
| unit | integrity.geometry yuv422p10le | PASS | got=(4147200, 2073600, 2) want=(4147200, 2073600, 2) |
| unit | integrity.geometry yuv444p10le | PASS | got=(4147200, 4147200, 2) want=(4147200, 4147200, 2) |
| unit | integrity.geometry yuv420p | PASS | got=(2073600, 518400, 1) want=(2073600, 518400, 1) |
| unit | integrity.geometry 4:2:2 frame bytes = 4 bytes/pixel (10-bit) | PASS | frame=8294400 |
| unit | dashboard 各任务 started 是实际开始时间（不同） | PASS | A=1795800833.007019 B=1795800833.3681407 |
| unit | dashboard 后启动任务的 queue_sec 为真实排队时间 | PASS | queue=0.4 |
| unit | dashboard elapsed 只计算实际运行时间 | PASS | A=0.2 B=0.1 |
| unit | gpu_align.policy fp64 | PASS |  |
| unit | gpu_align.policy fp32 | PASS |  |
| unit | gpu_align.policy hybrid | PASS |  |
| unit | gpu_align.policy off-like defaults fp32 | PASS |  |
| unit | gpu_align.peaks best index/lag | PASS | peak=WindowPeak(lag=1, signed_cc=0.9, abs_cc=0.9) |
| unit | gpu_align.peaks empty search | PASS |  |
| unit | gpu_align.peaks invalid window | PASS |  |
| unit | gpu_align.parity fp64 | PASS |  |
| unit | gpu_align.parity lag mismatch | PASS |  |
| unit | gpu_align.parity fp32 cc tolerance | PASS |  |
| unit | gpu_align.parity fp32 cc rejection | PASS |  |
| unit | gpu_align.surface parity | PASS |  |
| unit | gpu_align.surface mismatch | PASS |  |
| unit | gpu_align.off mode returns no session | PASS |  |
| unit | gpu_align.off literal is None | PASS |  |
| unit | gpu_align.available is bool | PASS |  |
| unit | gpu_pipeline.metrics current | PASS |  |
| unit | gpu_pipeline.metrics batches | PASS |  |
| unit | gpu_pipeline.metrics fallback | PASS |  |
| unit | gpu_pipeline.metrics gpu_active | PASS |  |
| unit | gpu_pipeline.metrics session counts | PASS |  |
| unit | gpu_pipeline.metrics cleared | PASS |  |
| unit | gpu_pipeline.run current | PASS |  |
| unit | gpu_pipeline.coarse same array | PASS |  |
| unit | gpu_pipeline.coarse hit | PASS |  |
| unit | gpu_pipeline.off session is none | PASS |  |
| unit | gpu_pipeline.run end | PASS |  |
| unit | gpu_pipeline.run off summary | PASS |  |
| unit | gpac 跨卷 relpath 确实会抛 ValueError (故障前提) | PASS |  |
| unit | gpac._opt 跨卷不抛异常且退回绝对路径 | PASS | got='Z:\\a\\b.mp4' |
| unit | gpac._opt 同卷仍相对化 | PASS | got='..\\a\\b.mp4' |
| unit | gpac._opt 无 base 时退回 cwd | PASS |  |
| unit | gpac._opt_spec 相对化 '#' 前部分 | PASS | got='..\\a\\b.mp4#video' |
| unit | gpac._rel_base 取目标所在目录 | PASS | base=F:\1KeyTranscoder\work\autotest |
| unit | gpac._rel_base 目录不存在时退回卷根 | PASS | base=Z:\ |
| unit | gpac 临时目录重定向到媒体卷 (TMP/TEMP/TMPDIR) | PASS | {'TMP': 'F:\\1KeyTranscoder\\work\\autotest\\gpac_temp_probe\\.gpactmp', 'TEMP': 'F:\\1KeyTranscoder\\work\\autotest\\gp |
| unit | gpac 无 cwd 时不改写系统 TMP | PASS |  |
| unit | gpac.py 所有 _opt 调用都显式传 base | PASS | 行号=[] |
| unit | gpac.py 用 _opt 的 _run 都钉住 cwd | PASS | 行号=[] |
| unit | tkhd 解析: moov 在 mdat 之后 | PASS | [{'version': 0, 'flags': 3, 'track_id': 1, 'alternate_group': 0, 'handler': 'vide'}, {'version': 0, 'flags': 2, 'track_i |
| unit | tkhd 归一: moov 在 mdat 之后 每轨 flags=7 / alt=0 | PASS | descs=['track 1 (vide): tkhd flags 3 -> 7, alternate_group 0 -> 0', 'track 2 (soun): tkhd flags 2 -> 7, alternate_group  |
| unit | tkhd 归一: moov 在 mdat 之后 文件大小/mdat 字节不变 | PASS | size 9812->9812 mdat_sha=480d8641d6c1 |
| unit | tkhd 归一: moov 在 mdat 之后 幂等 (第二次无改动) | PASS | [] |
| unit | tkhd 解析: moov 在 mdat 之前 (faststart) | PASS | [{'version': 0, 'flags': 3, 'track_id': 1, 'alternate_group': 0, 'handler': 'vide'}, {'version': 0, 'flags': 2, 'track_i |
| unit | tkhd 归一: moov 在 mdat 之前 (faststart) 每轨 flags=7 / alt=0 | PASS | descs=['track 1 (vide): tkhd flags 3 -> 7, alternate_group 0 -> 0', 'track 2 (soun): tkhd flags 2 -> 7, alternate_group  |
| unit | tkhd 归一: moov 在 mdat 之前 (faststart) 文件大小/mdat 字节不变 | PASS | size 9812->9812 mdat_sha=480d8641d6c1 |
| unit | tkhd 归一: moov 在 mdat 之前 (faststart) 幂等 (第二次无改动) | PASS | [] |
| unit | tkhd v1: 归一 flags=7 / alt=0 且 track id 正确 | PASS | descs=['track 1 (vide): tkhd flags 3 -> 7, alternate_group 0 -> 0', 'track 2 (soun): tkhd flags 2 -> 7, alternate_group  |
| unit | djipol: Action 4 → keep | PASS | tool='DJI OsmoAction4' action=True |
| unit | djipol: Action 5 (带空格) → keep | PASS | tool='DJI Osmo Action 5 Pro' action=True |
| unit | djipol: Action 6 → keep | PASS | tool='DJI OsmoAction6' action=True |
| unit | djipol: Pocket 3 → skip | PASS | tool='DJI OsmoPocket3' action=False |
| unit | djipol: Mavic 4 Pro → skip | PASS | tool='DJI Mavic4 Pro L3B' action=False |
| unit | djipol: Mini 4 Pro → skip | PASS | tool='DJI Mini4 Pro' action=False |
| unit | djipol: Air 3S → skip | PASS | tool='DJI Air3S' action=False |
| unit | djipol: Avata 2 → skip | PASS | tool='DJI Avata2' action=False |
| unit | djipol: 裸 Action 前缀 → keep | PASS | tool='DJI OsmoAction' action=True |
| unit | djipol: 空字符串 → skip | PASS | tool='' action=False |
| unit | djipol: None (识别失败) → skip | PASS | tool=None action=False |
| unit | djipol: 识别失败默认不保留 (fail-closed) | PASS | None -> False |
| unit | metapol: generic | PASS | family=generic keep=False reason=generic |
| unit | metapol: sony 默认保留 | PASS | family=sony keep=True reason=sony_rtmd |
| unit | metapol: sony --no-metadata 跳过 | PASS | family=sony keep=False reason=no_metadata |
| unit | metapol: dji Action 默认保留 | PASS | family=dji keep=True reason=dji_action_default |
| unit | metapol: dji Pocket 默认跳过 | PASS | family=dji keep=False reason=dji_default_skip |
| unit | metapol: dji Pocket --preserve-metadata 保留 | PASS | family=dji keep=True reason=dji_preserve_opt |
| unit | metapol: dji --no-metadata 优先于默认跳过 | PASS | family=dji keep=False reason=no_metadata |
| unit | metapol: dji 分段连接强制保留 | PASS | family=dji keep=True reason=dji_join_preserve |
| unit | metapol: dji 分段连接 + --no-metadata 跳过 | PASS | family=dji keep=False reason=no_metadata |
| unit | dji: 文件名解析 DJI_20261114212755_0006_D.MP4 | PASS | got=(datetime.datetime(2026, 11, 14, 21, 27, 55), 6) |
| unit | dji: 非 Action 文件名拒绝 IMG_0001.MP4 | PASS |  |
| unit | dji: 非 Action 文件名拒绝 DJI_20261114212755_0006_X.MP4 | PASS |  |
| unit | dji: 非 Action 文件名拒绝 DJI_20261114212755_0006_D | PASS |  |
| unit | dji: 非 Action 文件名拒绝 DJI_20261314212755_0006_D.MP4 | PASS |  |
| unit | dji: 3 段连续分段合并为 1 组 | PASS | groups=1 singles=0 |
| unit | dji: 时间不连续 -> 不合并 (2 个独立文件) | PASS | groups=0 singles=2 |
| unit | dji: 前段未接近 16 GB 切分点 -> 不合并 | PASS |  |
| unit | dji: 视频参数不同 -> 不合并 | PASS |  |
| unit | dji: 后段缺 djmd/dbgi -> 不合并 | PASS |  |
| unit | dji: 编号不连续 -> 不合并 | PASS |  |
| unit | dji: 不同目录 -> 不合并 | PASS |  |
| unit | dji: 单段不会自己成组 -> 独立文件 | PASS |  |
| unit | dji: staging 路径保持相对目录 + __joined 后缀 | PASS | got=E:\out\.dji_join_work_x\sub\DJI_20261115164247_0025_D__joined.MP4 |
| unit | dji: SegmentGroup.as_dict 汇总时长/段数 | PASS | 3 / 1800.0s |
| unit | dji: 计划报告 JSON 可解析且含 groups/sources | PASS | dji_join_plan.json |
| unit | dji: --dji-join 默认关闭 (默认 False) | PASS | got=False |
| unit | dji: --dji-join 打开连接开关 | PASS |  |
| unit | dji: --dji-join-keep-temp 默认关闭 | PASS |  |
| unit | dji: --dji-join-keep-temp 独立解析 | PASS |  |
| unit | dji: --async-integrity 默认开启且可显式关闭 | PASS |  |
| unit | dji: async encode-complete 释放下一组但不回收 joined 源 | PASS | released={0} allowed=2 |
| unit | dji: --dji-join + --no-metadata 可同时解析 | PASS |  |
| unit | dji: 硬件路径已接入 --no-metadata (BatchCtx.no_metadata) | PASS |  |
| unit | dji: --no-metadata 优先于 --dji-join 的默认保留 | PASS |  |
| unit | dji: --no-metadata 的 DJI/Sony 策略走普通转码路径 | PASS |  |
| unit | dji: 元数据轨判定 (meta/tmcd 丢, 视频/音频/字幕留) | PASS | wrong=[] |
| unit | dji: --no-metadata 在容器重封装处剥掉数据轨 | PASS |  |
| unit | dji: --dji-join + --repair 被拒绝 (rc=2) | PASS | rc=2 err=[FATAL] --dji-join is not supported in --repair mode (repair operates on already-produced archive files). |
| unit | dji: --dji-join + --retry-list 被拒绝 (rc=2) | PASS | rc=2 err=plit) sources, while --dji-join re-derives the input set.  Re-run without --dji-join against the joined sources |
| unit | dji: --channel-sync-transparent 已删除 (未知参数 rc=2) | PASS | rc=2 err=ync]
      1kt.py --input IN --output OUT --repair ...
1kt.py: error: unrecognized arguments: --channel-sync-tr |
| unit | dji: --remux --dji-join --channel-sync 放行 (rc=0) | PASS | rc=0 tail=surement serialized by global gate)
2026-11-28 01:33:57 | INFO | channel-sync summary | no file measured
2026- |
| unit | 2chpol: 4 条中 2 条健康 → 跳过 | PASS | tracks=4 healthy=2 enabled=True -> True |
| unit | 2chpol: 3 条中 2 条健康 → 跳过 | PASS | tracks=3 healthy=2 enabled=True -> True |
| unit | 2chpol: 4 条中 3 条健康 → 正常处理 | PASS | tracks=4 healthy=3 enabled=True -> False |
| unit | 2chpol: 全健康 → 正常处理 | PASS | tracks=4 healthy=4 enabled=True -> False |
| unit | 2chpol: 仅 1 条健康 → 交给锚点/失败路径 | PASS | tracks=4 healthy=1 enabled=True -> False |
| unit | 2chpol: 2 条音频流 (2CH 布局) → 不做该判定 | PASS | tracks=2 healthy=2 enabled=True -> False |
| unit | 2chpol: 显式关闭覆盖 → 恢复旧行为 | PASS | tracks=4 healthy=2 enabled=False -> False |
| unit | 2chpol: DEFAULTS 默认开启 | PASS | True |
| unit | 2chpol: 选项可经 effective_opts 覆盖 (在 _BOOL_KEYS 中) | PASS |  |
| unit | arch: DJI 数据轨 (djmd/dbgi/tmcd) 不要求 cdsc | PASS | SKIP 非 Sony 数据轨 ['dbgi', 'djmd', 'tmcd'], 不要求 tref/cdsc |
| unit | arch: rtmd 缺 cdsc -> FAIL | PASS | FAIL rtmd 数据轨存在, tref/cdsc=缺失 |
| unit | arch: rtmd + cdsc -> PASS | PASS | PASS rtmd 数据轨存在, tref/cdsc=有 |
| unit | arch: AAC (mp4a) 不触发 CTR-07 in24 检查 | PASS | SKIP 非 PCM 音频条目 ['mp4a'] |
| unit | arch: PCM in24 -> WARN (已知陷阱) | PASS | WARN PCM sample entry=['in24'] — in24 是已知陷阱 (应为 ipcm) |
| unit | arch: .part.mov 识别为半成品 | PASS |  |
| unit | arch: mvhd/容器时长不一致触发可修判定 | PASS |  |
| unit | arch: 无容器问题时不触发修复 | PASS |  |
| unit | arch: unreadable -> UNREADABLE | PASS |  |
| unit | arch: partial -> PARTIAL | PASS |  |
| unit | arch: container_fixed + 无 FAIL -> REPAIRED | PASS |  |
| unit | arch: container_fixed + 有 FAIL -> FAILED | PASS |  |
| unit | arch: applied + metadata identical -> REPAIRED | PASS |  |
| unit | arch: applied + metadata mismatch -> FAILED | PASS |  |
| unit | arch: no_fix_needed -> NOOP | PASS |  |
| unit | arch: PCM fourcc 集合含 ipcm/in24、不含 mp4a | PASS |  |
| unit | x265.UHQ.rd 值域合法 | PASS |  |
| unit | x265.UHQ.info=false (可复现) | PASS |  |
| unit | x265.UHQ.no-strong-intra-smoothing 开启 | PASS |  |
| unit | x265.UHQ.level 6.2 | PASS |  |
| unit | x265.HQ.rd 值域合法 | PASS |  |
| unit | x265.HQ.info=false (可复现) | PASS |  |
| unit | x265.HQ.no-strong-intra-smoothing 开启 | PASS |  |
| unit | x265.HQ.level 6.2 | PASS |  |
| unit | x265.SMALL.rd 值域合法 | PASS |  |
| unit | x265.SMALL.info=false (可复现) | PASS |  |
| unit | x265.SMALL.no-strong-intra-smoothing 开启 | PASS |  |
| unit | x265.SMALL.level 6.2 | PASS |  |
| unit | x265.FAST.rd 值域合法 | PASS |  |
| unit | x265.FAST.info=false (可复现) | PASS |  |
| unit | x265.FAST.no-strong-intra-smoothing 开启 | PASS |  |
| unit | x265.FAST.level 6.2 | PASS |  |
| unit | x265.CPB 钳位 ≤240000 | PASS | bufsize=157500 |
| unit | x265.CPB 审计链 | PASS | audit=dynamic_vbv |
| unit | fmt.plan NVENC HEVC 422/10 保真 | PASS |  |
| unit | fmt.plan QSV HEVC 422/10 跟随能力（与 NVENC 对齐） | PASS |  |
| unit | fmt.plan x265 HEVC 422/10 保真 | PASS |  |
| unit | fmt.plan SVT-AV1 422/10 转 420/10（AV1 能力） | PASS |  |
| unit | fmt.x265 pix_fmt 422/10 | PASS | got=yuv422p10le |
| unit | fmt.x265 pix_fmt 420/8 默认统一 10bit | PASS | got=yuv420p10le |
| unit | fmt.svtav1 pix_fmt 8-bit 源也统一 420/10 | PASS | got=yuv420p10le |
| unit | fmt.manual depth/chroma override | PASS | FormatPlan(chroma='4:2:0', depth=8, downgrade=False, reason='manual_output_format', manual=True) |
| unit | nvenc.UHQ max_bitrate 跟随 x265 动态 VBV | PASS | max=105000 vbv=157500 |
| unit | nvenc.UHQ 审计源分类 | PASS | audit={'mode': 'dynamic_vbv', 'source_class': 'HIGH_BITRATE_LONG_GOP', 'normalized_ob': 0.30171, 'ob_kbps': 150000.0, 'f |
| unit | nvenc.HQ max_bitrate/vbv 跟随动态表 | PASS | max=75000 vbv=150000 |
| unit | nvenc 未知 OB 回退静态表 | PASS | max=80000 vbv=240000 |
| unit | qsv static maxrate/VBV 不变 | PASS | qsv.json must not follow dynamic VBV |
| unit | resize.default algo is lanczos | PASS | lanczos |
| unit | resize.algo choices narrowed | PASS | bilinear/bicubic/lanczos |
| unit | resize.parse WxH | PASS |  |
| unit | resize.scale factor 0.5 -> 1080p | PASS |  |
| unit | resize.scale factor 0.25 -> 960x540 | PASS |  |
| unit | resize.scale factor 2 -> 4K | PASS |  |
| unit | resize.scale portrait keeps aspect | PASS |  |
| unit | resize.exact ignores aspect | PASS |  |
| unit | resize.reject 1921x1080 | PASS |  |
| unit | resize.reject 0x1080 | PASS |  |
| unit | resize.reject 1920 | PASS |  |
| unit | resize.reject abcx1080 | PASS |  |
| unit | resize.reject scale 0 | PASS |  |
| unit | resize.reject scale -1 | PASS |  |
| unit | resize.reject scale nan | PASS |  |
| unit | resize.reject scale inf | PASS |  |
| unit | resize.nvenc tool advertises resize | PASS |  |
| unit | resize.qsv tool advertises resize | PASS |  |
| unit | resize.nvenc command args | PASS |  |
| unit | resize.qsv command args | PASS |  |
| unit | resize.no option -> no scaling args | PASS |  |
| unit | resize.helper rejects VCE | PASS | VCE has no entry point |
| unit | resize.x265 cuda hw filter | PASS | ffmpeg -init_hw_device  -hwaccel cuda -hwaccel_device cuda -hwaccel_output_format cuda -c:v hevc_cuvid -i in.mp4 -vf sca |
| unit | resize.x265 qsv hw filter | PASS | ffmpeg -init_hw_device  -hwaccel qsv -hwaccel_device qsv -hwaccel_output_format qsv -c:v hevc_qsv -i in.mp4 -vf vpp_qsv= |
| unit | resize.x265 software fallback filter | PASS | ffmpeg -i in.mp4 -vf scale=w=1920:h=1080:flags=lanczos -c:v libx265 out.mov |
| unit | quality.opts 默认值 | PASS | keys=['enabled', 'garbage_psnr_db', 'max_duration_sec', 'max_garbage_frac', 'psnr_min_db', 'sample_rate', 'ssim_min'] |
| unit | quality.opts 覆盖+忽略未知 | PASS | rate=3 |
| unit | quality.opts 非法值回退默认 | PASS | bad={'enabled': True, 'sample_rate': 10, 'max_duration_sec': 60.0, 'psnr_min_db': 25.0, 'ssim_min': 0.8, 'garbage_psnr_d |
| unit | quality.sample 确定性 1-in-10 | PASS | picked=87/1000 |
| unit | quality.evaluate 阈值判定 | PASS | psnr 20.00 < 25.0 dB | ssim 0.7000 < 0.8 | 垃圾帧占比 0.050 > 0.02 | psnr 缺失; ssim 缺失 |
| unit | quality.parse stats 逐帧 | PASS | vals=[45.0, 10.0, 44.0] |
| unit | versions.report json+csv | PASS | json=env_versions.json csv=env_versions.csv |
| unit | workdir.正常结束 -> job 目录被删除 | PASS | exists=False |
| unit | workdir.正常结束 -> .1ktwork 根目录保留 | PASS | root=True |
| unit | workdir.异常退出 -> job 目录仍被删除 | PASS | exists=False |
| unit | workdir.Ctrl-C 中断 -> job 目录被删除 | PASS | exists=False |
| unit | workdir.report.json 在删除前被持久化 | PASS | kept=C:\Users\吴汶睿\AppData\Local\Temp\1kt_workdir_npx1jurk_reports\job-rep.json |
| unit | workdir.报告无法持久化时 -> 目录被保留 (不丢报告) | PASS | exists=True |
| unit | workdir.--keep-work -> job 目录保留 | PASS | exists=True |
| unit | workdir.共享 caps 缓存不被删除 | PASS |  |
| unit | workdir.并发中其它 job 目录不被删除 | PASS |  |
| unit | workdir..1ktwork 根目录不被删除 | PASS |  |
| unit | workdir.重复清理是幂等的 (已不存在 = 成功) | PASS | True/True |
| unit | workdir.硬件路径 cleanup_work_dir 复用同一实现 | PASS | delegates |
| unit | src.Sony 来源被识别 (rtmd 数据轨) | PASS | sony |
| unit | src.非 Sony 来源被识别 | PASS | non_sony |
| unit | src.DJI 来源不是 Sony (djmd != rtmd) | PASS | non_sony |
| unit | src.探测为空 -> unknown (不猜) | PASS | empty probe -> unknown |
| unit | src.复用 core.batch_hw.is_sony_source (不重新实现检测) | PASS | delegates to the existing detector |
| unit | src.不按文件名/分辨率猜测来源 | PASS |  |
| unit | route.Sony + nvenc -> 软件读端 | PASS | avsw |
| unit | route.Sony + nvenc 的原因是来源安全策略 | PASS | sony_hardware_decode_safety |
| unit | route.Sony + nvenc 不报警告 (是预防, 不是失败) | PASS | 0 warning(s) |
| unit | route.Sony + qsv -> 软件读端 | PASS | avsw |
| unit | route.Sony + qsv 的原因是来源安全策略 | PASS | sony_hardware_decode_safety |
| unit | route.Sony + qsv 不报警告 (是预防, 不是失败) | PASS | 0 warning(s) |
| unit | route.非 Sony + nvenc -> 硬件读端 | PASS | avhw |
| unit | route.非 Sony + qsv -> 硬件读端 | PASS | avhw |
| unit | route.白名单外的非 Sony 组合仍走硬件 (allowlist 不再是准入门槛) | PASS | reader=avhw reason=native_hw_integrity_ok |
| unit | route.非 Sony H.264 8bit 也走硬件 | PASS | native_hw_integrity_ok |
| unit | route.来源未知 -> 尝试硬件并记录为未知 | PASS | reader=avhw reason=source_unclassified |
| unit | route.带 seek 时非 Sony 也拒绝硬解 (读端不等价) | PASS | seek_not_equivalent |
| unit | route.已知能力拒绝 (QSV h264 4:2:2 10bit) 仍拒绝 | PASS | capability_refused |
| unit | route.同格式 NVENC 未被拒绝 (拒绝是按后端的实测事实) | PASS | reader=avhw |
| unit | route.本运行记住的设备/格式失败仍拒绝重试 | PASS | reader_unavailable |
| unit | route.Sony 的原因不因其它拒绝条件而改变 | PASS | sony_hardware_decode_safety |
| unit | route.policy=require 下 Sony 明确失败 (不静默软解) | PASS | require_unmet |
| unit | route.全网格决策可复现 | PASS | 18 decisions |
| unit | route.每条决策都带 source_kind 字段 | PASS |  |
| unit | argv.NVEnc 硬解请求 --avhw | PASS | C:\t\NVEncC64.exe -i C:/x/in.mp4 --avhw --video-track 1 |
| unit | argv.NVEnc 软解请求 --avsw | PASS | C:\t\NVEncC64.exe -i C:/x/in.mp4 --avsw --video-track 1 |
| unit | argv.QSV 硬解请求 --avhw | PASS | C:\t\QSVEncC64.exe -i C:/x/in.mp4 --avhw --video-track 1 |
| unit | argv.QSV 软解请求 --avsw | PASS | C:\t\QSVEncC64.exe -i C:/x/in.mp4 --avsw --video-track 1 |
| unit | argv.读端是源文件本身 (不是 stdin) | PASS | -i C:/x/in.mp4 |
| unit | pipe.生产路径无 FFmpeg 帧馈送 (decode_pipe/rung_pipe) | PASS |  |
| unit | pipe.生产路径无 y4m 管道改写 | PASS |  |
| unit | pipe.run_hw_tool 无 decode_pipe 形参 | PASS |  |
| unit | pipe.run_hw_tool 无 feeder 进程处理 | PASS |  |
| unit | pipe.hwdecode_ffmpeg 不再导出管道 API | PASS |  |
| unit | sony.nvenc 只跑一次软解 rung | PASS | 1 command(s) |
| unit | sony.nvenc argv 用 --avsw 且用已部署二进制 | PASS | C:\t\NVEncC64.exe -i F:\1KeyTranscoder\work\autotest\native_decode\src.mp4 |
| unit | sony.nvenc 从未尝试 --avhw | PASS | 1 command(s), hw=0 |
| unit | sony.nvenc 不把这个决定记成回退 (无告警) | PASS | 0 warning(s) |
| unit | sony.qsv 只跑一次软解 rung | PASS | 1 command(s) |
| unit | sony.qsv argv 用 --avsw 且用已部署二进制 | PASS | C:\t\QSVEncC64.exe -i F:\1KeyTranscoder\work\autotest\native_decode\src.mp4 |
| unit | sony.qsv 从未尝试 --avhw | PASS | 1 command(s), hw=0 |
| unit | sony.qsv 不把这个决定记成回退 (无告警) | PASS | 0 warning(s) |
| unit | nonson.nvenc 先试 --avhw | PASS | C:\t\NVEncC64.exe -i F:\1KeyTranscoder\work\autotest\native_decode\src.mp4 |
| unit | nonson.nvenc --avhw 使用已部署二进制 | PASS | C:\t\NVEncC64.exe |
| unit | nonson.nvenc 完整性失败后回退 --avsw | PASS | 2 command(s), 1 software |
| unit | nonson.nvenc 被拒产物在回退前已删除 | PASS | software rung saw existing output=False |
| unit | nonson.nvenc 每次重试前都无旧产物 | PASS | 1 rerun(s) |
| unit | nonson.nvenc 硬解最多一次 + 软解最多一次 | PASS | hw=1 sw=1 |
| unit | nonson.nvenc 回退原因被记录 | PASS | 2 warning(s) |
| unit | nonson.qsv 先试 --avhw | PASS | C:\t\QSVEncC64.exe -i F:\1KeyTranscoder\work\autotest\native_decode\src.mp4 |
| unit | nonson.qsv --avhw 使用已部署二进制 | PASS | C:\t\QSVEncC64.exe |
| unit | nonson.qsv 完整性失败后回退 --avsw | PASS | 2 command(s), 1 software |
| unit | nonson.qsv 被拒产物在回退前已删除 | PASS | software rung saw existing output=False |
| unit | nonson.qsv 每次重试前都无旧产物 | PASS | 1 rerun(s) |
| unit | nonson.qsv 硬解最多一次 + 软解最多一次 | PASS | hw=1 sw=1 |
| unit | nonson.qsv 回退原因被记录 | PASS | 2 warning(s) |
| unit | unknown.来源未知时尝试 --avhw (并记录为未分类) | PASS | C:\t\NVEncC64.exe -i F:\1KeyTranscoder\work\autotest\native_decode\src.mp4 |
| unit | seek.带 seek 时从不尝试 --avhw | PASS | 1 command(s) |
| unit | seek.带 seek 时出声说明原因 | PASS | 1 warning(s) |
| unit | refusal.能力拒绝时路由给出 capability_refused 且不请求硬件 | PASS | capability_refused |
| unit | require.Sony 来源下 require 硬解失败 (不静默软解) | PASS | [FATAL] policy=require but Sony XAVC source (rtmd track present): the hardware reader lose |
| unit | audit.DECODE_DECISION 记录 source_kind | PASS |  |
| unit | audit.DECODE_DECISION 记录 decode_reader | PASS |  |
| unit | audit.DECODE_DECISION 记录 decode_policy | PASS |  |
| unit | audit.DECODE_DECISION 记录 route_reason | PASS |  |
| unit | audit.DECODE_DECISION 记录 hardware_integrity | PASS |  |
| unit | audit.DECODE_DECISION 记录 software_fallback | PASS |  |
| unit | audit.DECODE_DECISION 记录 fallback_reason | PASS |  |
| unit | audit.DECODE_DECISION 记录 final_status | PASS |  |
| unit | audit.DECODE_DECISION 记录 actual_encoder | PASS |  |
| unit | audit.回退标记只由完整性拒绝设置 | PASS | fallback_reason assigned in the integrity branch only |
| unit | ffmpeg.x265 仍获得 FFmpeg 原生硬解参数 | PASS | ffmpeg.exe -hide_banner -nostdin -init_hw_device cuda=cu:0 -hwaccel cuda -hwaccel_device c |
| unit | ffmpeg.x265 硬解插入在 -i 之前, 滤镜在其后 | PASS | ffmpeg.exe -hide_banner -nostdin -init_hw_device cuda=cu:0 -hwaccel cuda -hwaccel_device c |
| unit | ffmpeg.x265 编码参数逐字保留 | PASS |  |
| unit | ffmpeg.x265 无 y4m 中介 | PASS | C:/x/out.mkv |
| unit | ffmpeg.软件计划不改写 FFmpeg argv (逐字相同) | PASS |  |
| unit | ffmpeg.输入不匹配时拒绝改写 (不猜) | PASS | apply_decode_plan: no '-i C:/x/other.mp4' found in argv; refusing to g |
| unit | ffmpeg.SVT-AV1 同样获得 FFmpeg 硬解参数 | PASS |  |
| unit | research.研究版解析器仍保留 (provenance 资料未删除) | PASS | role=unusable reason=not_proven |
| unit | research.生产编码路径不调用 resolve_decode_tool | PASS | quarantined from production routing |
| unit | research.--avhw 使用 backend.tool (已部署二进制) | PASS |  |
| unit | research.装船构建仍被识别 (防误用闸门保留) | PASS | tools/NVEncC_9.31_x64/NVEncC64.exe -> stock |
| unit | agg.独立 summary 的 scope 是 latest_per_test | PASS | latest_per_test |
| unit | agg.独立 summary 不声称有运行窗口 | PASS | '' |
| unit | agg.独立 summary 报告矩阵定义数 | PASS | matrix_definitions=85 |
| unit | agg.独立 summary 区分 considered / in_scope / sat_out | PASS | 2/2/0 |
| unit | agg.状态计数与 in_scope 相加一致 | PASS | 1+1+0+0=2 |
| unit | agg.单次运行 scope=current_invocation | PASS | current_invocation |
| unit | agg.单次运行全部计入 | PASS | in_scope=2 PASS=2 |
| unit | agg.部分运行只计入本次执行的测试 | PASS | in_scope=1 PASS=1 |
| unit | agg.部分运行把旧的 PASS 计入 sat out (不冒充本次证据) | PASS | sat_out=2 |
| unit | agg.旧 PASS 不会出现在本次 gate 的 PASS 计数里 | PASS | gate PASS=1 total=1 |
| unit | agg.gate 报告被排除的记录数 (按 gate 分别统计) | PASS | stale_total=2 stale_pass=1 |
| unit | agg.未参与本次运行的旧 FAIL 不被静默抹除 (仍在 sat out 列表) | PASS | ['HD-G06: FAIL (2026-10-01T00:00:02+00:00)'] |
| unit | agg.旧 PASS 当前 FAIL -> 本次 gate 判 BLOCKED | PASS | FAIL=1 status=BLOCKED |
| unit | agg.当前 FAIL 不会被旧 PASS 覆盖 | PASS | 0/1 |
| unit | agg.旧 FAIL 当前 PASS -> 本次判 READY FOR REVIEW | PASS | status=READY FOR REVIEW FAIL=0 |
| unit | agg.BLOCKED 与 SKIP 都不计入 PASS | PASS | PASS=1 BLOCKED=1 SKIP=1 |
| unit | agg.SKIP 被归类为素材缺失 | PASS | {'fixture_absent': 1} |
| unit | agg.research 用例如实记为 BLOCKED (未转为 PASS) | PASS | BLOCKED=1 PASS=0 |
| unit | agg.P0 BLOCKED 使 research gate 判 BLOCKED | PASS | BLOCKED |
| unit | agg.无时间戳的记录不计入本次运行 (保守方向) | PASS | in_scope=1 sat_out=1 |
| unit | agg.无时间戳的记录在 sat out 中可辨认 | PASS | [] |
| unit | agg.无法解析的时间戳被排除而不抛异常 | PASS | in_scope=0 sat_out=1 |
| unit | agg.无法解析的运行窗口退化为 latest_per_test | PASS | latest_per_test |
| unit | agg.scope=all_results 跳过窗口过滤 | PASS | all_results/1 |
| unit | agg._partition 只把窗口内的记录算作本次 | PASS | fresh=['HD-B01'] stale=['HD-B02'] |
| unit | agg._partition 无窗口时全部计入且 sat out 为空 | PASS | fresh=2 |
| unit | hist.latest 文件每测试一条 (被覆盖) | PASS | 1 record(s), status=FAIL |
| unit | hist.history 文件是追加的 (旧 PASS 保留) | PASS | 2 record(s): ['PASS', 'FAIL'] |
| unit | hist.load_history 读回全部记录 | PASS | 2 |
| unit | agg.最新结果每个测试只有一条 (无重复/无孤儿) | PASS | 2 record(s): ['HD-B01', 'HD-B02'] |
| unit | agg.历史文件记录每一次执行 (4 次 save -> 4 条) | PASS | 4 record(s) |
| unit | cls.A 原始 Sony XAVC (含 rtmd) -> sony | PASS | sony |
| unit | cls.B 去掉元数据轨的 Sony -> non_sony (已记录的语义缺口) | PASS | non_sony: 'classified not-Sony' != 'confirmed not Sony' |
| unit | cls.B 该缺口会被路由放大为 --avhw 尝试 (integrity gate 兜底) | PASS | Sony-with-stripped-metadata is routed like non-Sony; the post-encode integrity gate is what prevents a short file being  |
| unit | cls.C probe 缺少 data 轨信息 -> non_sony (非 unknown) | PASS | non_sony |
| unit | cls.C 缺 codec_tag_string 不会抛异常 | PASS | missing keys are treated as 'no rtmd', not as an error |
| unit | cls.D 普通非 Sony 视频 (无 rtmd) -> non_sony | PASS |  |
| unit | cls.D 其它厂商的 data 轨不会被当成 Sony | PASS | djmd/dbgi != rtmd |
| unit | cls.E 无 streams -> unknown | PASS | empty probe is unknown, not a guess in either direction |
| unit | cls.E unknown 不等于 non_sony (语义不同) | PASS | unknown vs non_sony |
| unit | cls.rtmd 只在 data 轨上才算 Sony | PASS | a video stream carrying the rtmd tag is not the marker |
| unit | cls.大小写敏感 (RTMD 不算) | PASS | the tag is compared exactly |
| unit | cls.rtmd 与新 format box 同时存在时仍判 sony | PASS |  |
| unit | cls.分类器不按文件名/扩展名/分辨率/码率猜测 | PASS | forbidden identifiers found: none |
| unit | cls.项目内只有一个 Sony 检测实现 | PASS | delegates to the authoritative detector |
| unit | cls.real 真实 Sony 素材可用 | FAIL | no real Sony sample on disk; classification against a real probe is UNTESTED here |
| unit | cls.finding: major_brand 对比 | FAIL | corpus absent (sony=0 dji=0) |
| unit | channel_sync.numpy/scipy 可用 | PASS |  |
| unit | channel_sync.2ch 默认不对齐 | PASS | channel_count_out_of_range: 2 (<min: 默认不做对齐) |
| unit | channel_sync.1ch 默认不对齐 | PASS | channel_count_out_of_range: 1 (<min: 默认不做对齐) |
| unit | channel_sync.非 PCM 不对齐 | PASS | non_pcm_audio: codec=aac |
| unit | channel_sync.4xmono PCM 对齐 | PASS |  |
| unit | channel_sync.opts 默认值 | PASS |  |
| unit | channel_sync.整数延迟 1223 样本 | PASS | measured 1223.00 |
| unit | channel_sync.整数延迟 1350 样本 | PASS | measured 1350.00 |
| unit | channel_sync.参考通道=0 | PASS |  |
| unit | channel_sync.有线通道≈0 | PASS | 0.00 |
| unit | channel_sync.恒定判定 | PASS |  |
| unit | channel_sync.置信度>0.5 | PASS |  |
| unit | channel_sync.分数延迟 ±0.15 | PASS | measured 1223.387 |
| unit | channel_sync.修正+复检 残差<0.05ms | PASS | residuals=['-0.0000', '-0.0000', '0.0000', '-0.0000'] |
| unit | channel_sync.反相检测+延迟正确 | PASS | polarity=-1 delay=500.00 |
| unit | channel_sync.静音 nan + 原样保留 | PASS |  |
| unit | channel_sync.单流 4ch 展开为 4 个独立声道 (A6) | PASS |  |
| unit | channel_sync.单条 stereo (2ch) 不自动对齐 | PASS | channel_count_out_of_range: 2 (<min: 默认不做对齐) |
| unit | channel_sync.多声道中间 WAV 用源精度 | PASS |  |
| unit | p1.numpy/scipy 可用 | PASS |  |
| unit | p1.algo_version 2.3.0-p1 | PASS |  |
| unit | p1.默认纯整数移位 (无 sinc 键) | PASS |  |
| unit | p1.锚点候选回退 CH1>CH2>…>CH8 (2026-10-29 A4) | PASS |  |
| unit | p1.transparent 默认关 | PASS |  |
| unit | p1.旧键 max_lag_seconds 映射 search_window_ms | PASS |  |
| unit | p1.废弃键 reference_stream 忽略 | PASS |  |
| unit | p1.44.1kHz 显式拒绝 | PASS | unsupported_sample_rate: 44100 |
| unit | p1.96kHz 接受 | PASS |  |
| unit | p1.混合采样率拒绝 | PASS | mixed_sample_rates: [48000, 96000] |
| unit | p1.s16be 大端接受 | PASS |  |
| unit | p1.s24be 大端接受 (A7M5 XAVC-S) | PASS |  |
| unit | p1.f32be 大端接受 | PASS |  |
| unit | p1.非 PCM 拒绝 | PASS | non_pcm_audio: codec=aac |
| unit | p1.ipcm 源 -> MP4 muxer (保持 ipcm) | PASS |  |
| unit | p1.fpcm 源 -> MP4 muxer | PASS |  |
| unit | p1.QuickTime PCM entry 保持 MOV muxer | PASS |  |
| unit | p1.shift 正向整数 1223 (前移+尾补零) | PASS |  |
| unit | p1.shift 负向整数 -900 (后移+头补零) | PASS |  |
| unit | p1.shift 分数 1223.4 -> rint=1223 (与整数移位一致) | PASS |  |
| unit | p1.shift 分数 -0.4 -> rint=0 (样本值不变) | PASS |  |
| unit | p1.路径输入为有界窗口流 (非整文件映射) | PASS |  |
| unit | p1.窗口读取与 ndarray 切片一致 | PASS |  |
| unit | p1.越界窗口自动裁剪 (不报错/不补零) | PASS |  |
| unit | p1.64MB 整轨扫描后工作集增量有界 (<= 32 MB, 实测 3.1 MB) | PASS |  |
| unit | p1.48k 整数 +1223 | PASS | measured 1223.00 conf 0.88 |
| unit | p1.48k 整数 -900 | PASS | measured -900.00 |
| unit | p1.48k 已对齐 ≈0 | PASS | measured 0.00 |
| unit | p1.48k 分数 1223.4 相位精估 ±0.15 | PASS | fine=1223.400 r2=1.000 |
| unit | p1.整数修正复检残差 <0.05ms | PASS | -0.0000ms |
| unit | p1.复检测出 0.4 样本残余 (相位斜率) | PASS | 0.0083ms |
| unit | p1.96k 整数 +2446 | PASS | measured 2446.00 |
| unit | p1.96k 分数 2446.6 相位精估 ±0.15 | PASS | fine=2446.600 |
| unit | p1.中途 50ms 跳变 -> non_constant | PASS | spread=2400smp mad=0.00ms ppm=13081.2 |
| unit | p1.6s 上 10ppm (0.06ms) -> constant (材料性门) | PASS | ppm=10.9 drift_total=0.061ms |
| unit | p1.30s 上 10ppm (0.3ms) -> non_constant | PASS | ppm=10.0 drift_total=0.298ms |
| unit | p1.100ms 超窗 -> 窄窗不可测 + 宽窗测出 | PASS | narrow_usable=0 wide=4800.0 |
| unit | p1.反相 polarity=-1 延迟正确 | PASS | polarity=-1 delay=500.00 |
| unit | p1.估计确定性 (bit 级一致) | PASS |  |
| unit | p1g.numpy/scipy 可用 | PASS |  |
| unit | p1g.分组锚点默认关闭 (策略变更非缺陷修复) | PASS |  |
| unit | p1g.分组默认阈值 1.3 | PASS |  |
| unit | p1g.分组默认 200 帧/对 | PASS |  |
| unit | p1g.分组最少样本 30 | PASS |  |
| unit | p1g.opts 归一 (bool/float/int) | PASS | enabled=True thr=1.45 n=120 |
| unit | p1g.同源强度明显高于异源 | PASS | same=7.79 diff=0.92 |
| unit | p1g.异源落在噪声底附近 (≈1, 低于阈值 1.3) | PASS | diff=0.92 |
| unit | p1g.静音轨 -> 有效样本 0 (RMS 门), 不参与建组 | PASS | samples=0.0 median=nan |
| unit | p1g.素材过短 -> frames_total=0 且 samples=0 | PASS | frames_total=0.0 |
| unit | p1g.强度采样确定性 (固定种子) | PASS |  |
| unit | p1g.反相仍判同源 (极性感知) | PASS | pos=6.02 neg=6.02 |
| unit | p1g.两组 [[C1,C2],[C3,C4]] | PASS | [[0, 1], [2, 3]] |
| unit | p1g.四轨同源 -> 单组 (与现行单锚点等价) | PASS | [[0, 1, 2, 3]] |
| unit | p1g.全部不相关 -> 四个孤立点 (无可修) | PASS | [[0], [1], [2], [3]] |
| unit | p1g.样本不足的对不连边 (死轨高比值也不会并组) | PASS | [[0], [1], [2, 3]] |
| unit | p1g.nan 强度不连边 | PASS | [[0], [1], [2, 3]] |
| unit | p1g.单链接链式合并 (已知局限, 记录行为) | PASS | [[0, 1, 2], [3]] |
| unit | p1g.三轨 [C1,C2] + 孤立 C3 | PASS | [[0, 1], [2]] |
| unit | p1g.三轨同源 -> 单组 | PASS | [[0, 1, 2]] |
| unit | p1g.跨越界轨的边被忽略 | PASS | [[0, 1], [2]] |
| unit | p1g.组内锚点 [C1,C2] -> C1 | PASS |  |
| unit | p1g.组内锚点 [C3,C4] -> C3 (与主锚点同序) | PASS |  |
| unit | p1g.组内锚点 [C1,C2,C4] -> C4 | PASS |  |
| unit | p1g.单成员组锚点 = 自己 | PASS |  |
| unit | p1g.单组四轨的组锚点 == 生产主锚点 (结构性零回归) | PASS |  |
| unit | p12c.run_channel_sync 暴露 restore_metadata 钩子 | PASS | ['source', 'ffmpeg', 'work_dir', 'streams', 'opts', 'log', 'transparent', 'dst', 'gpac', 'restore_metadata'] |
| unit | p12c.钩子默认 None (不改变既有调用点) | PASS |  |
| unit | p12c.生产 remux 只用 audio-fix 结果 (transparent=False), 不再走透明容器分支 | PASS | transparent=False present=True |
| unit | p12c.透明分支缺钩子 -> ValueError (而不是静默剥元数据) | PASS | ValueError: transparent channel-sync requires the restore_metadata hook: the audio-sync layer must not import the contai |
| unit | p12c.该失败发生在任何工作之前 (先于读文件/探测) | PASS | 源路径不存在却先报契约错误 —— 说明检查在入口 |
| unit | p12c.非透明路径不需要钩子 | PASS |  |
| unit | p12c.音频同步层不 import 容器/元数据层 (依赖倒置成立) | PASS | leaks=[] |
| unit | p12c.容器层恢复函数保留 hook 的 6 个位置参数 | PASS | ['source', 'adds', 'dst', 'work_dir', 'gpac', 'log', 'bundle', 'bundle_dir', 'ftyp_from_source', 'brand', 'add_brands'] |
| unit | p12c.hook 的扩展参数都是 keyword-only 且有默认值 (老调用点不破) | PASS | [('bundle', 'KEYWORD_ONLY'), ('bundle_dir', 'KEYWORD_ONLY'), ('ftyp_from_source', 'KEYWORD_ONLY'), ('brand', 'KEYWORD_ON |
| unit | p12c.restore_sony_container 是推荐名且与旧名同一实现 | PASS |  |
| unit | p12c.fast-restore 入口就绪 (in-place + copy + 结构校验) | PASS | threshold=2147483648 B |
| unit | p12c.fast restore 是唯一容器恢复路径 (in-place 优先, copy 兜底, 无多趟 GPAC 回退) | PASS | inplace=1 copy=1 multipass=False |
| unit | p12c.set_fast_restore_mode 保留为空兼容垫片 (多趟模式已删) | PASS |  |
| unit | p12c.编码路径也切到 fast restore (pipeline 调 restore_sony_container) | PASS | pipeline calls=2 |
| unit | p12c.Sony kind -> run_checks | PASS |  |
| unit | p12c.Sony 路由传 video_reencoded=False | PASS |  |
| unit | p12c.Sony 路由保留请求的 level (--check 不被忽略) | PASS | level='full' |
| unit | p12c.Sony 路由传入 prepared 的 known_facts | PASS | known_facts={'rtmd_sha256': 'x'} |
| unit | p12c.Sony 路由返回真实 summary | PASS |  |
| unit | p12c.DJI kind -> run_dji_check | PASS | calls=['dji'] |
| unit | p12c.DJI 路由传 video_reencoded=False | PASS |  |
| unit | p12c.DJI 路由保留请求的 level (--check 不被忽略) | PASS |  |
| unit | p12c.generic kind -> 通用硬校验 (不走 Sony/DJI 扫描器) | PASS | calls=['generic'] |
| unit | p12c.generic 校验按 audio_replaced 决定是否比音频 payload | PASS |  |
| unit | p12c.--no-metadata -> 容器/帧校验 (不适用的元数据扫描被跳过) | PASS | calls=['container'] |
| unit | p12c.--no-metadata 校验要求数据轨已剥掉 | PASS |  |
| unit | p12c.校验发现 MODIFIED -> RuntimeError (remux 硬校验失败语义) | PASS | RuntimeError: validation failed (full): {"PRESERVED": 0, "MODIFIED": 2} |
| unit | p12c.验证器异常 -> 向上抛出 (remux 捕获后删产物/重试/判失败) | PASS | 不把异常伪造成 PASS |
| unit | p12c.分类路由: rtmd -> sony, djmd -> dji, 其它 -> unknown | PASS | kinds={'sony': 'sony', 'dji': 'dji', 'plain': 'unknown'} |
| unit | p12c.分类失败不猜 (probe 异常 -> unknown, 不误判成 Sony/DJI) | PASS |  |
| unit | p12c.checker.py 的 run_checks 接受 video_reencoded | PASS |  |
| unit | p12c.checker.py video_reencoded 默认 True (编码路径语义不变) | PASS |  |
| unit | p12c.checker.py 跳过 PSNR 的分支由 not video_reencoded 守着 | PASS |  |
| unit | p12c.checker.py 跳过时给出 SKIPPED_NOT_APPLICABLE (不伪装成 PASS) | PASS |  |
| unit | p12c.dji.py 的 run_dji_check 接受 video_reencoded | PASS |  |
| unit | p12c.dji.py video_reencoded 默认 True (编码路径语义不变) | PASS |  |
| unit | p12c.dji.py 跳过 PSNR 的分支由 not video_reencoded 守着 | PASS |  |
| unit | p12c.dji.py 跳过时给出 SKIPPED_NOT_APPLICABLE (不伪装成 PASS) | PASS |  |
| unit | p12c.最小幅度默认 5 样本 | PASS | 5 |
| unit | p12c.最小幅度进 _INT_KEYS (字符串可被强制成 int) | PASS |  |
| unit | p12c.0 样本 -> 不动 | PASS |  |
| unit | p12c.1 样本 -> 不动 | PASS |  |
| unit | p12c.3 样本 -> 不动 | PASS |  |
| unit | p12c.4 样本 -> 不动 | PASS |  |
| unit | p12c.5 样本 -> 不动 | PASS |  |
| unit | p12c.6 样本 -> 修 | PASS |  |
| unit | p12c.7 样本 -> 修 | PASS |  |
| unit | p12c.37 样本 -> 修 | PASS |  |
| unit | p12c.39 样本 -> 修 | PASS |  |
| unit | p12c.944 样本 -> 修 | PASS |  |
| unit | p12c.负位移对称 (-5 不动) | PASS |  |
| unit | p12c.负位移对称 (-6 修) | PASS |  |
| unit | p12c.亚样本位移不动 | PASS |  |
| unit | p12c.毫米带优先 (3 样本也属 0.0625ms, 仍不动) | PASS |  |
| unit | p12c.thr=0 时 3 样本变为可修 (门是可配置的) | PASS |  |
| unit | p12c.thr=0 也修不了 2 样本 (0.0417ms 仍在 aligned_max_ms 内) | PASS |  |
| unit | p12c.两条门是或关系: 0 样本恒不动 | PASS |  |
| unit | p12c.真实归档的最大位移 +1222 不受影响 | PASS |  |
| unit | p12c.精确模式默认关闭 | PASS |  |
| unit | p12c.精确模式进 _BOOL_KEYS (字符串可被强制成 bool) | PASS |  |
| unit | p12c.分级候选是 (1,2), 都不粗于常规门 | PASS | (1, 2) |
| unit | p12c.常规门 5 样本必须比最粗的候选更粗 | PASS |  |
| unit | p12c.无候选 -> 不动 (tier 回到常规门) | PASS |  |
| unit | p12c.全部残差 <=1 样本 -> tier 1 全采纳 | PASS | 1 {0, 1, 2} {} |
| unit | p12c.有一轨 1 样本不达标 -> 退 tier 2 并放弃 |shift|==2 | PASS | 2 {1} {0: '|shift| <= 2 at tier 2'} |
| unit | p12c.1 与 2 样本都不可行 -> 退回常规门并全部放弃 | PASS | 5 set() {0: 'residual 2.70 samples exceeds tier 2', 1: 'residual 4.00 samples exceeds tier 2'} |
| unit | p12c.边界: 残差恰为 1.000 样本 -> tier 1 采纳 | PASS |  |
| unit | p12c.边界: 残差 1.0001 样本 -> 不进 tier 1 | PASS | 2 {0} |
| unit | p12c.只有 |shift|==2 且 1 样本可验 -> tier 1 采纳它 | PASS |  |
| unit | p12c.只有 |shift|==2 且 1 样本不可验 -> tier 2 放弃它 | PASS | 2 set() {0: '|shift| <= 2 at tier 2'} |
| unit | p12c.|shift|<=1 的候选在 tier 1 就被放弃 (门本来就不修它) | PASS | {1} {0: '|shift| <= 1 at tier 1'} |
| unit | p12d.remux/编码入口的 TV 开关被覆写 (enabled/policy/coordinate) | PASS | True hold latest-start |
| unit | p12d.未给 TV 开关时 config/DEFAULTS 原样保留 | PASS |  |
| unit | p12d.只给 policy 不打开 time_varying (与经典入口同义) | PASS |  |
| unit | p12d.显式关闭 --channel-sync-tv 不会被当成 None | PASS |  |
| unit | p12d.TV 覆盖实现只有一份 (production/cli.py, 不再各写一份) | PASS | defs=['_apply_time_varying_cli'] |
| unit | p12d.编码入口与 remux 入口共用 _build_channel_sync_opts | PASS | run call sites=2 |
| unit | p12d.remux 报告保留同步终态 applied | PASS | 'applied' / 'detail-applied' |
| unit | p12d.remux 报告保留同步终态 already_aligned | PASS | 'already_aligned' / 'detail-already_aligned' |
| unit | p12d.remux 报告保留同步终态 not_eligible | PASS | 'not_eligible' / 'detail-not_eligible' |
| unit | p12d.remux 报告保留同步终态 measure_failed | PASS | 'measure_failed' / 'detail-measure_failed' |
| unit | p12d.remux 报告保留同步终态 verify_failed | PASS | 'verify_failed' / 'detail-verify_failed' |
| unit | p12d.remux 报告保留同步终态 time_varying_failed | PASS | 'time_varying_failed' / 'detail-time_varying_failed' |
| unit | p12d.remux 报告逐轨保留 decision/shift (可审计) | PASS | {'status': 'applied', 'detail': None, 'anchor_stream': 1, 'result_scope': 'partial', 'file_copied': None, 'audio_files': |
| unit | p12d.remux 逐文件报告 + 汇总 failed 计数都已落盘 | PASS |  |
| unit | p13a.verify_max_rel 默认 0.0 (关闭, 与旧行为一致) | PASS |  |
| unit | p13b.recheck_windows 默认 1 (只看中部锚段) | PASS |  |
| unit | p13c.verify_max_rel 在 _FLOAT_KEYS 里 (否则会被静默丢掉) | PASS |  |
| unit | p13d.recheck_windows 在 _INT_KEYS 里 (否则会被静默丢掉) | PASS |  |
| unit | p13e.effective_opts 保留 verify_max_rel=0.05 | PASS | 0.05 |
| unit | p13f.effective_opts 把 recheck_windows 归一为 int 3 | PASS |  |
| unit | p13g.相对门打开后有效门 = max(0.05, delay*rel): 20.79ms -> 1.0395ms | PASS |  |
| unit | p13h.相对门对小位移不放宽: 1ms -> 仍 0.05ms | PASS |  |
| unit | p13i.anchor_len 计算与旧实现一致 | PASS |  |
| unit | p13j.center_frac=0.5 用 (n-anchor_len)//2 (逐位复现旧公式) | PASS |  |
| unit | p13k.恒定偏移: 单窗测得 ~12 采样 (合成) | PASS | 0.2500ms = 12.00 samples |
| unit | p13l.非恒定偏移: 中部单窗看不到尾部的大偏移 (合成) | PASS | middle=6.00 samples |
| unit | p13m.非恒定偏移: 三窗取最差才能看到 ~30 采样 (合成) | PASS | values=[6.0, 6.0, 30.0] |
| unit | p13n.三窗之间的差 > 多窗才有的信息量 | PASS | spread=0.5000ms |
| unit | p13o.多窗返回 3 个值且 worst 取 |最大| | PASS |  |
| unit | p13p.多窗结果与单窗同量级 (恒定偏移, 合成) | PASS | worst=12.00 samples |
| unit | p13q.短于锚段的片段仍可复检 (锚段收缩, 不得返回 nan) | PASS | 0.1875 ms |
| unit | p13r.短片段多窗同样可测 (窗口收缩, 非 nan) | PASS | values=[0.1875, 0.1875, 0.1875] |
| unit | p13s.verify_agree_samples 默认 0 (关闭) | PASS |  |
| unit | p13t.verify_agree_samples 在 _INT_KEYS 里 | PASS |  |
| unit | p13u.estimate_disagreement 计入估计层失败原因 | PASS |  |
| unit | p13v.effective_opts 归一 verify_agree_samples 为 int | PASS |  |
| unit | p13w.独立估计与 shift 一致 -> 放行 | PASS | 0.0 |
| unit | p13x.独立估计差 60 采样 -> 拒绝并给出差值 | PASS | 60.0 |
| unit | p13y.差 1 采样在容差内 -> 放行 (粗护栏, 不替代精测) | PASS | 1.0 |
| unit | p13z.测量记录总是带 accepted 字段 (放行也要可审计) | PASS |  |
| unit | p14a.materiality_k 默认 0.0 (关闭) | PASS |  |
| unit | p14b.materiality_k 在 _FLOAT_KEYS 里 | PASS |  |
| unit | p14c.k<=0 -> 不接受 (关闭时与旧实现一致) | PASS |  |
| unit | p14d.15.4 倍比值 -> 接受并给出证据 | PASS | 15.427 |
| unit | p14e.2 倍比值 -> 不接受 (不足 k 倍) | PASS |  |
| unit | p14f.位移为 nan -> 不接受 (不可判定不当 0) | PASS |  |
| unit | p14g.位移为 0 -> 比值 inf, 接受 | PASS |  |
| unit | p14h.恰好等于 k 倍 -> 接受 (边界含等号) | PASS | 3.0 |
| unit | p14i.字符串 k 可被归一 (CLI 传参路径) | PASS |  |
| unit | p14j.effective_opts 归一 materiality_k=3 | PASS |  |
| unit | p14k.verify_agree_veto 默认 False (只诊断不否决) | PASS |  |
| unit | p14l.verify_agree_veto 在 _BOOL_KEYS 里 | PASS |  |
| unit | p14m.verify_agree_rel 默认 0 (关闭) | PASS |  |
| unit | p14n.verify_agree_sigma 默认 0 (关闭) | PASS |  |
| unit | p14o.容差 = max(绝对, 相对, sigma) 取最宽 | PASS | {'tolerance_samples': 24.0, 'basis': 'relative', 'window_spread_ms': 0.10000000000000142} |
| unit | p14p.相对项 = rel×|delay| = 0.02×1200 = 24 采样 | PASS | {'tolerance_samples': 24.0, 'basis': 'relative', 'window_spread_ms': 0.10000000000000142} |
| unit | p15a.track_reference 默认 False (关闭) | PASS |  |
| unit | p15b.track_reference 在 _BOOL_KEYS 里 | PASS |  |
| unit | p15c.链式合成: 6.76ms + 913 采样 = 25.78ms | PASS | 25.781 |
| unit | p15d.合成是加法 (符号约定与 shift_stream 一致) | PASS |  |
| unit | p15e.非有限延迟 -> None (不可用不当 0) | PASS |  |
| unit | p15f.非整数参考移位 -> None | PASS |  |
| unit | p16a.PRODUCTION_OPTS 的键都在 DEFAULTS 里 | PASS |  |
| unit | p16b.PRODUCTION_OPTS 含 track_reference=True | PASS |  |
| unit | p16c.PRODUCTION_OPTS 含 materiality_k=3 | PASS |  |
| unit | p16d.production_opts() 而不改库默认 | PASS |  |
| unit | p16e.调用方覆盖优先于 profile | PASS |  |
| unit | p16f.值为 None 的键不擦掉 profile | PASS |  |
| unit | p16g.effective_opts 归一后 profile 生效值正确 | PASS |  |
| unit | long_take.numpy/scipy 可用 | PASS |  |
| unit | long_take.分块抽取 == 整文件 decimate | PASS | len=24000/24000 max|diff|=2.71e-08 |
| unit | long_take.常量 +123 采样精确恢复 | PASS | n=11 delays=[123.0] |
| unit | long_take.常量 -200 采样精确恢复 | PASS | n=11 delays=[-200.0] |
| unit | long_take.返回结构/几何/首窗 | PASS | keys=True row=True geom=True n=11 initial=123 |
| unit | long_take.复用 coarse 缓存结果一致 | PASS | cached=11 rows |
| unit | long_take.路径输入(有界读取)与 ndarray 一致 | PASS | n=11 rows |
| unit | long_take.线性漂移 0->240 误差<=2 采样 | PASS | n_win=239 valid=239 max|err|=0.00 median=0.00 |
| unit | long_take.反相: polarity=-1 且滞后 77 | PASS | rejected=0 pol_ok=True lag_ok=True |
| unit | long_take.独立噪声无可信窗 | PASS | valid=0/11 initial_valid=False |
| unit | long_take.连续性沿真分支 (错误峰更强) | PASS | win4 got=110.0 expect=110.0 radius=96 |
| unit | long_take.短于窗的输入 n_windows=0 | PASS | n_win=0 |
| unit | long_take.空输入 n_windows=0 | PASS | n_win=0 |
| unit | long_take.两次运行逐位一致 | PASS | n=11 |
| unit | long_take.ref.numpy 可用 | PASS |  |
| unit | long_take.ref 中值滤波剔除孤立 130 采样跳变 | PASS | ok=True max|dev|=0.00 |
| unit | long_take.ref 对照: round-2 口径保留跳变 (≥100) | PASS | legacy max|dev|=120.0 |
| unit | long_take.ref 自适应限幅跟住 0.5 采样/s 真实漂移 | PASS | ok=True max|err|=0.00 |
| unit | long_take.ref 对照: 固定 30 限幅会压出阶梯 (误差>50) | PASS | fixed max|err|=360.0 |
| unit | long_take.ref 整数移位 +5 逐样本精确/越界补零 | PASS | executed=True n=192000 exact=1 |
| unit | long_take.ref 分数移位 +2.5 = 全局线性插值 | PASS | max|diff|=2.98e-08 |
| unit | long_take.ref 负移位 -5: 开头补零且其余精确 | PASS | zero_ok=True rest_ok=True |
| unit | audio.T1 mono 声道数/布局 | PASS | 1 mono ('FC',) |
| unit | audio.T2 stereo 声道名 | PASS |  |
| unit | audio.T3 4CH 单流 -> 4 channel | PASS | ('FL', 'FR', 'FC', 'BC') |
| unit | audio.T4 4×mono stream -> 4 stream / 4 channel | PASS | [1, 2, 3, 4] |
| unit | audio.T5 2×stereo -> 2 stream / 4 channel | PASS |  |
| unit | audio.T6 未知布局不丢流 | PASS | layout_source=layout_missing |
| unit | audio.T6 未知布局字符串安全退化 | PASS |  |
| unit | audio.T6 布局/声道数不符不按错位命名 | PASS |  |
| unit | audio.normalize_channel_layout | PASS |  |
| unit | audio.T7 metadata 缺失 | PASS |  |
| unit | audio.T7 metadata 存在 | PASS |  |
| unit | audio.T8 sample_fmt 缺失/未知 -> UNKNOWN | PASS |  |
| unit | audio.T8 sample_rate/duration/bit_rate 缺失安全 | PASS |  |
| unit | audio.非音频流被忽略 + audio_position 正确 | PASS |  |
| unit | audio.非法输入不崩溃 | PASS |  |
| unit | audio.track.4CH 流不得塌缩成不可再分的 1 个对象 | PASS | a2c0-1-2-3 |
| unit | audio.track.4CH 可取单通道 (身份保留) | PASS |  |
| unit | audio.track.剔除通道保持顺序 | PASS |  |
| unit | audio.track.PER_CHANNEL 4CH -> 4 单通道 track | PASS |  |
| unit | audio.track.4×mono -> 4 track 各 1 channel | PASS |  |
| unit | audio.track.2×stereo -> 2 track / 4 channel | PASS |  |
| unit | audio.track.role 默认 unknown 且不自动推断 | PASS |  |
| unit | audio.track.role 显式赋值需理由 | PASS |  |
| unit | audio.track.builder 等价入口 | PASS |  |
| unit | audio.plan 默认 = 全选 + 保留原始 | PASS |  |
| unit | audio.plan 选择集过滤未知 id | PASS |  |
| unit | audio.plan 预留字段不改变默认判定 | PASS |  |
| unit | audio.plan.select_channels 返回新对象不污染原 track | PASS |  |
| unit | audio.sync success/offset_samples/offset_ms 正确保存 | PASS | status=success off=960.0 |
| unit | audio.sync anchor -> already_aligned | PASS |  |
| unit | audio.sync low_confidence / non_constant 映射 | PASS |  |
| unit | audio.sync 不破坏原始 stream/channel 身份 | PASS |  |
| unit | audio.sync track 汇总反映声道结果 | PASS |  |
| unit | audio.sync 文件级 not_eligible -> not_applicable | PASS |  |
| unit | audio.sync 文件级 tool_missing -> not_applicable | PASS |  |
| unit | audio.sync 文件级 measure_failed -> failed | PASS |  |
| unit | audio.sync 无报告 = not_processed | PASS |  |
| unit | audio.sync 未知 reason 归 FAILED 不崩溃 | PASS |  |
| unit | audio.sync success 用实际移位量 shift_samples | PASS |  |
| unit | audio.json.stream 往返稳定 | PASS |  |
| unit | audio.json.channel 往返稳定 | PASS |  |
| unit | audio.json.track 往返稳定 | PASS |  |
| unit | audio.json.plan 往返稳定 (含同步结果) | PASS |  |
| unit | audio.json.sample 与 §十三 示例同形 | PASS |  |
| unit | audio.json.from_dict 读回示例 (channel) | PASS |  |
| unit | audio.json 纯 JSON 可编码 (无不可序列化对象) | PASS |  |
| unit | audio.json 未来字段/未知 enum 不崩溃 | PASS |  |
| unit | audio.json.model_version 常量 | PASS |  |
| unit | audio.raw 原始 dict 原样保留 | PASS |  |
| unit | audio.真实 s24be/s32 照实保存 | PASS |  |
| unit | audio.to_dict 深拷贝 (外部修改不回写模型) | PASS |  |
| unit | audio.plan.to_dict 深拷贝 | PASS |  |
| unit | audio2.T1 单 MP4 + 单 audio stream | PASS | ['cam:s1:c0'] |
| unit | audio2.T2 MP4 + 4CH | PASS |  |
| unit | audio2.T3 MP4 + 2×2CH | PASS |  |
| unit | audio2.T4 MP4 + 4×mono | PASS |  |
| unit | audio2.T5 MP4 + 外挂 mono WAV | PASS | shares_timeline=False |
| unit | audio2.T6 MP4 + 外挂 stereo WAV | PASS |  |
| unit | audio2.T7 MP4 + 外挂 4CH WAV | PASS |  |
| unit | audio2.T8 MP4 + 多个外部 WAV | PASS |  |
| unit | audio2.WAV 不是另一套模型 (与 media 同构) | PASS |  |
| unit | audio2.重复 source_id 明确报错 | PASS |  |
| unit | audio2.source_id + stream_index 唯一定位一条流 | PASS |  |
| unit | audio2.AudioStream/AudioChannel 身份含 source | PASS |  |
| unit | audio2.跨来源同名 stream/channel 不碰撞 | PASS | camera:s0:c0 vs recorder:s0:c0 |
| unit | audio2.外挂来源时间轴可表达且不推断 | PASS |  |
| unit | audio2.multi-source plan 默认 = 全选 + 保留原始 | PASS | ['camera:a2c0-1-2-3', 'recorder:a0c0-1'] |
| unit | audio2.plan 默认 spec = 整流 copy (不进 filtergraph) | PASS |  |
| unit | audio2.source_plan 与 build_multi_source_plan 等价 | PASS |  |
| unit | audio2.audio_position 与 stream_index 不混淆 | PASS |  |
| unit | audio2.T9 4CH 全选 | PASS |  |
| unit | audio2.T10 4CH 选择 [0,2] | PASS |  |
| unit | audio2.T11 2×2CH 选择其中一个 stereo stream | PASS |  |
| unit | audio2.T12 2×2CH 跨 stream 选择 (stream0:L + stream1:R) | PASS |  |
| unit | audio2.T13 MP4 + WAV 跨 source 选择 | PASS |  |
| unit | audio2.select_sources 按来源选择 | PASS |  |
| unit | audio2.select_sources 多来源全选 | PASS |  |
| unit | audio2.exclude_channels 保持源顺序 | PASS |  |
| unit | audio2.选择不改源对象身份 | PASS |  |
| unit | audio2.选择不破坏源模型 (原始声道仍在) | PASS |  |
| unit | audio2.选择返回新计划而非破坏原计划 | PASS |  |
| unit | audio2.T14 identity mapping | PASS |  |
| unit | audio2.STREAM_COPY 仅当恰好整流自然顺序 | PASS |  |
| unit | audio2.T15 4CH reorder (2,0,3,1) | PASS | [2, 0, 3, 1] |
| unit | audio2.T15 reorder 不报 stream_copy | PASS |  |
| unit | audio2.T16 跨来源 mapping (camera:c2, wav:c0, camera:c0) | PASS | ops=['channel_filter', 'channel_filter', 'channel_filter'] |
| unit | audio2.T17 duplicate source rejection | PASS | audio_mapping_output_order |
| unit | audio2.T18 missing source rejection | PASS | audio_source_not_found |
| unit | audio2.T19 missing channel rejection | PASS | audio_channel_not_found |
| unit | audio2.T19 missing stream rejection | PASS | audio_stream_not_found |
| unit | audio2.非法 id rejection | PASS |  |
| unit | audio2.map_channel 指定单个输出位置 | PASS |  |
| unit | audio2.模块级 map_channels/select_channels 便捷入口 | PASS |  |
| unit | audio2.D CH1+CH3 selection 仍是两个独立源声道 | PASS |  |
| unit | audio2.D selection 不产生任何 PCM 合成 (每输出恰好 1 源) | PASS |  |
| unit | audio2.D mapping 独立于 selection (顺序可变) | PASS |  |
| unit | audio2.D 选择 3 个只映射 2 个 -> audio_mix_not_supported | PASS |  |
| unit | audio2.D 显式 mix_mode -> audio_mix_not_supported | PASS |  |
| unit | audio2.D N 源 -> 1 输出 = audio_mix_not_supported (结构性) | PASS | ['audio_mix_not_supported', 'audio_mapping_output_order'] |
| unit | audio2.V6 mapping 未选择的声道被拒 | PASS |  |
| unit | audio2.V5 output index 必须连续 (0,2 被拒) | PASS |  |
| unit | audio2.V4 选择集重复身份被拒 | PASS |  |
| unit | audio2.E 选择+映射后 source 身份与 sync 全保留 | PASS | {'channel_id': 'camera:s2:c2', 'source_id': 'camera', 'source_type': 'media', 'stream_index': 2, 'channel_index': 2, 'sy |
| unit | audio2.E output 0 -> camera:s2:c2 -> +960 samples 可追溯 | PASS |  |
| unit | audio2.E AudioOutputTrack 继承 sync | PASS |  |
| unit | audio2.output track = 一个 source channel (单通道输出) | PASS |  |
| unit | audio2.output track 可承载整条 source track (整流) | PASS |  |
| unit | audio2.output track metadata 记录音频序号 (供 -map 0:a:N) | PASS |  |
| unit | audio2.output track 不携带 mixer 参数 | PASS |  |
| unit | audio2.跨来源输出单元按来源分段 | PASS |  |
| unit | audio2.输出单元可承载重排后的多个源声道 | PASS |  |
| unit | audio2.spec 不持有 PCM / 不执行 ffmpeg / JSON 兼容 | PASS |  |
| unit | audio2.spec output index 稳定且连续 | PASS |  |
| unit | audio2.spec 每通道身份完整 | PASS |  |
| unit | audio2.spec 不含 mixer 参数 | PASS |  |
| unit | audio2.spec dry-run 摘要可用 | PASS |  |
| unit | audio2.spec 校验失败不抛异常 (dry-run 友好) | PASS |  |
| unit | audio2.F AudioSource 往返 | PASS |  |
| unit | audio2.F AudioStream 往返 (含 source_id/timing) | PASS |  |
| unit | audio2.F AudioChannel 往返 (含 source_id) | PASS |  |
| unit | audio2.F AudioTrack 往返 (含 source_id) | PASS |  |
| unit | audio2.F AudioPlan 往返 (含 sources/selection/mapping) | PASS |  |
| unit | audio2.F mapping plan 往返 | PASS |  |
| unit | audio2.F AudioMapSpec 往返 | PASS |  |
| unit | audio2.F AudioOutputTrack / ChannelRef 往返 | PASS |  |
| unit | audio2.F AudioTiming 往返 | PASS |  |
| unit | audio2.F model_version 提升到 2 | PASS |  |
| unit | audio2.F from_dict 容忍未来字段 | PASS |  |
| unit | audio2.§21 默认音频路径 = -map 0 + -c:a copy (未改) | PASS | argv=['copy', '-fps_mode', 'passthrough', '-x265-params', 'keyint=60', '-movflags', '+use_metadata_tags', 'x.part.mp4'] |
| unit | audio2.§22 未新增音频 CLI | PASS |  |
| unit | l1.p3a.样本/秒换算 (6.006s@48k = 288288) | PASS |  |
| unit | l1.p3a.offset 统一换算 timeline = source - offset | PASS |  |
| unit | l1.p3a.RenderPolicy 只实现 UNION/EXPLICIT | PASS |  |
| unit | l1.p3a.T1 单来源 1000 -> 1000 samples | PASS | {'sample_rate': 48000, 'start_sample': 0, 'end_sample': 1000, 'duration_samples': 1000, 'duration_seconds': 0.020833, 'd |
| unit | l1.p3a.T2 双来源等长 -> 1000 samples | PASS |  |
| unit | l1.p3a.T3 A=1000 B=800 -> UNION 1000; B 尾部 200 补静音 | PASS | bounds=(0, 800) |
| unit | l1.p3a.T4 A=800 B=1000 -> UNION 1000; A 尾部补静音 | PASS |  |
| unit | l1.p3a.T5 B offset=+100 (晚到) -> timeline [-100,700): 前移修正 | PASS | bounds=(-100, 700) start=-100 |
| unit | l1.p3a.T6 B offset=-100 (早到) -> timeline [100,900): 头部补静音 | PASS | bounds=(100, 900) start=0 |
| unit | l1.p3a.T7 两源 timeline overlap 允许 (输出声道仍独立) | PASS |  |
| unit | l1.p3a.T8 完全不 overlap -> 并集仍完整 (不需要共同区间) | PASS |  |
| unit | l1.p3a.采样率不一致 -> audio_sample_rate_mismatch (不 resample) | PASS | audio_sample_rate_mismatch |
| unit | l1.p3a.duration 无法确定 -> audio_duration_unknown (不猜) | PASS | audio_duration_unknown |
| unit | l1.p3a.显式 duration=480 samples 覆盖并集推导 | PASS |  |
| unit | l1.p3a.INTERSECTION 为预留未实现 (显式拒绝, 不假装支持) | PASS | audio_timeline_invalid |
| unit | l1.p3a.shift_stream(+10) 前移: in[40] -> out[30] | PASS | argmax=30 |
| unit | l1.p3a.shift_stream(-10) 后移: in[40] -> out[50] | PASS | argmax=50 |
| unit | l1.p3a.offset 换算与 channel_sync 实测同向 (timeline = source - offset) | PASS |  |
| unit | l1.p3a.impulse +960: 两轨 impulse 对齐到同一 timeline 位置 | PASS | ok=True peaks=[[1960], [1960]] start=-960 errors=[] |
| unit | l1.p3a.impulse -960: 内容后移 960 (窗口 0..4960) | PASS | peaks=[[1000], [2920]] frames=4960 start=0 errors=[] |
| unit | l1.p3a.未测量 (not_processed) 不施加任何移位 | PASS | peaks=[[1000], [1960]] |
| unit | l1.p3a.low_confidence 的 offset 不被应用 (只用成功结论) | PASS | peaks=[[1000], [1960]] |
| unit | l1.p3a.T2 4CH -> 4CH: out[i] == in[i] | PASS | peaks=[[100], [200], [300], [400]] shape=(1000, 4) |
| unit | l1.p3a.T3 4CH reorder [2,0,3,1] 逐样本精确 | PASS | peaks=[[300], [100], [400], [200]] order=['cam:s0:c2', 'cam:s0:c0', 'cam:s0:c3', 'cam:s0:c1'] |
| unit | l1.p3a.T3b UNION: 长 source 不截断, 短 source 尾部确定性静音 | PASS | shape=(1000, 5) tailmax=0.0 silence=200 |
| unit | l1.p3a.T12 header 声明 1000 / 实际 600 -> 检测 mismatch | PASS | [{"reason": "audio_duration_metadata_mismatch", "stream_id": "short:s0", "declared_samples": 1000, "actual_samples": 600 |
| unit | l1.p3a.T12 派生窗口以**实际解码**为准 (单来源输出 600 而非 1000) | PASS | frames=600 |
| unit | l1.p3a.T12 多来源时 UNION 取长 (cam 1000 不被误导的 metadata 截断) | PASS | frames=1000 |
| unit | l1.p3a.T4 4CH -> CH3 输出 mono 且样本精确相等 | PASS | shape=(1000, 1) |
| unit | l1.p3a.T5 跨来源 2×2CH 重排 (L2R2L1R1) 精确 | PASS | peaks=[[20], [40], [10], [30]] err=[] |
| unit | l1.p3a.T6 4×mono 跨流重排 (4,2,1,3) 不塌缩 | PASS | peaks=[[80], [60], [50], [70]] |
| unit | l1.p3a.T7 外挂 WAV -> WAV 逐样本 bit-exact | PASS | shape=(777, 2) |
| unit | l1.p3a.T8 camera+WAV 跨来源 3 声道 routing (无相加) | PASS | peaks=[[7], [15], [5]] err=[] |
| unit | l1.p3a.T9 不同采样率 -> audio_sample_rate_mismatch 且不产出文件 | PASS | ['audio_sample_rate_mismatch'] |
| unit | l1.p3a.T10 s16/s24/s32 -> canonical float32 满量程归一 | PASS | 写入-读回-渲染三段一致 |
| unit | l1.p3a.WAV pcm16 往返 (sample rate/channels/bits/frames) | PASS | err=3.052e-05 tol=4.578e-05 bits=16 |
| unit | l1.p3a.WAV pcm24 往返 (sample rate/channels/bits/frames) | PASS | err=1.192e-07 tol=1.788e-07 bits=24 |
| unit | l1.p3a.WAV pcm32 往返 (sample rate/channels/bits/frames) | PASS | err=1.164e-10 tol=6.985e-10 bits=32 |
| unit | l1.p3a.WAV float32 往返 (sample rate/channels/bits/frames) | PASS | err=0.000e+00 tol=0.000e+00 bits=32 |
| unit | l1.p3a.WAV header 精确: riff/data 与实际字节数一致 | PASS | riff=8060 size=8068 |
| unit | l1.p3a.float32 输出 bit-exact 且 EXTENSIBLE 带 channel mask | PASS | err=0.0 mask=0x33 |
| unit | l1.p3a.24-bit 与 float 不依赖标准库 wave (EXTENSIBLE fmt=40B) | PASS | fmt_code=1 |
| unit | l1.p3a.单声道写经典 PCM 头 (不滥用 EXTENSIBLE) | PASS |  |
| unit | l1.p3a.T13 写入样本数与声明不符 -> 报错且不留半成品 | PASS |  |
| unit | l1.p3a.WAV 命名稳定且可编程 | PASS | {'单声道': 'camera_s2c2.wav', '单来源整流': 'camera_all.wav', '映射': 'camera_s2c2_r2031.wav', '跨来源': 'multi_mix.wav'} |
| unit | l1.p3a.同名输出不覆盖 (自动 -2 后缀) | PASS |  |
| unit | l1.p3a.非 WAV 输入明确拒绝 (audio_pcm_format_unsupported) | PASS |  |
| unit | l1.p3a.T9/T10 EOF=1024 (边界/中间) 全 chunk 划分 byte-identical | PASS | shapes={(1024, 2)} distinct=1 |
| unit | l1.p3a.T9/T10 EOF=1025 (边界/中间) 全 chunk 划分 byte-identical | PASS | shapes={(1025, 2)} distinct=1 |
| unit | l1.p3a.T9/T10 EOF=4096 (边界/中间) 全 chunk 划分 byte-identical | PASS | shapes={(4096, 2)} distinct=1 |
| unit | l1.p3a.T9/T10 EOF=4097 (边界/中间) 全 chunk 划分 byte-identical | PASS | shapes={(4097, 2)} distinct=1 |
| unit | l1.p3a.T11 chunk 1/7/256/1024/4096 -> byte-identical 输出 | PASS | {"1": "579487b152d18ba8d0cef9c969e60625df893cd09ef33e582f3e31ebe03210f7", "7": "579487b152d18ba8d0cef9c969e60625df893cd0 |
| unit | l1.p3a.T11 impulse 位置与 chunk 无关 (含 +480/-240 offset) | PASS | [[940], [1199], [282], [111]] |
| unit | l1.p3a.silence_samples (routing 1000f+400f, 2 输出声道) = 600 | PASS | silence=600 frames=1000 output_channels=2 |
| unit | l1.p3a.长素材 (30s×4CH float32 源) chunked 渲染成功 | PASS | frames=1440000 errors=[] |
| unit | l1.p3a.长素材渲染内存增长受 chunk 限制 (非全量载入) | PASS | ΔWorkingSet=1.625MB (chunk=16384 frames ≈ 0.34s ≈ 5.2MB) |
| unit | l1.p3a.每流只解码一次 (无重复 decode) | PASS | [{"stream_id": "long:s0", "source_id": "long", "stream_index": 0, "sample_rate": 48000, "channel_count": 4, "declared_sa |
| unit | l1.p3b.gain 线性标度 (0dB=1.0, -6dB≈0.5012, +6dB≈1.9953) | PASS |  |
| unit | l1.p3b.N->1: 1.0×0.5 + 1.0×0.5 = 1.0 (sample-exact) | PASS | value=1.0 errors=[] |
| unit | l1.p3b.峰值可分解到逐输入贡献 (Σ contributions = peak) | PASS | [{'channel_id': 'a:s0:c0', 'gain': 0.5, 'sample': 1.0, 'contribution': 0.5}, {'channel_id': 'b:s0:c0', 'gain': 0.5, 'sam |
| unit | l1.p3b.相位相消: 1.0×0.5 + (-1.0)×0.5 = 0.0 | PASS | value=0.0 |
| unit | l1.p3b.overflow + detect: 2.0 原样保留, |sum|>1 被计数 | PASS | value=2.0 stats={'outputs': 1, 'frames': 400, 'peak': 2.0, 'clip_count': 1, 'policy': 'detect'} |
| unit | l1.p3b.不自动 normalize (非峰值样本保持 0, 未被整体缩放) | PASS |  |
| unit | l1.p3b.overflow + hard_clip: 显式裁到 1.0 且记录 hard_clipped | PASS | value=1.0 hard_clipped=1 |
| unit | l1.p3b.overflow + error: audio_mix_clipping 且不产出文件 | PASS | ['audio_mix_clipping'] |
| unit | l1.p3b.float32 输出允许 over-range (2.0 原样写出) | PASS | value=2.0 |
| unit | l1.p3b.PCM16 输出: 2.0 被格式裁剪到 32767 (≈0.99997) | PASS | value=0.999969482421875 format_clip=1 |
| unit | l1.p3b.两路独立混音bus (L=L_cam+L_rec, R=R_cam+R_rec) | PASS | L=0.375 R=0.375 |
| unit | l1.p3b.混音不重新定义 EOF: 短 source EOF 后等同静音, 长 source 继续 | PASS | frames=1000 v200=0.5 tail=0.0 |
| unit | l1.p3b.silence_samples 走 base timeline (混音图不恒报满) | PASS | silence=0 total=1000 |
| unit | l1.p3b.offset 在混音中同样生效: 晚到 60 的轨被前移后与另一轨求和 | PASS | timeline_peak=[[1000]] window=[-60,1200) v=1.0 |
| unit | l1.p3b.混音引用了不存在的声道 -> audio_channel_not_found | PASS | ['audio_channel_not_found'] |
| unit | l1.p3b.混音输出 index 不连续 -> audio_mix_invalid | PASS | ['audio_mix_invalid'] |
| unit | l1.p3b.负增益 -> audio_mix_invalid (不做相位反相作为常规增益) | PASS | ['audio_mix_invalid'] |
| unit | l1.p3b.MixBus JSON 往返 (gain / gain_db / policy) | PASS |  |
| unit | l1.p3b.AudioPlan.mix_buses JSON 往返 + is_default 因混音为假 | PASS | mix_buses=[{"mix_mode": "sum", "sinks": [{"output_index": 0, "inputs": [{"channel_id": "a:s0:c0", "gain": 0.5, "gain_db" |
| unit | l1.p3b.-map 规格仍拒绝混音 (audio_mix_not_supported, 两阶段契约并存) | PASS | ['audio_mix_not_supported'] |
| unit | l1.p3b.混音 chunk 7/256/1024/4096 -> byte-identical 输出 | PASS | {"7": "f7448dd35e71d6b1c2f19ae7c9038d215e804dda96bc97ca14bab95d801e6496", "256": "f7448dd35e71d6b1c2f19ae7c9038d215e804d |
| unit | l1.p3b.混音 impulse 位置与 peak/clip 统计均与 chunk 无关 | PASS | peaks=[[111, 1140], [282, 700]] |
| unit | l1.p3b.图等价: 1:1 混音图 == 路由图 (逐样本, 含重排) | PASS | route_ok=True mix_ok=True peaks=[[300], [100], [400], [200]] |
| unit | l1.p3b.WAV exporter 不实现 mixing (混音图与路由图共用同一 exporter) | PASS |  |
| unit | l1.p3b.混音结果与读取传输层无关 (ffmpeg 管道 == span 文件读取) | PASS | pipe=True reader=True |
| unit | sync.空 reference -> reference_missing (不存在隐式默认 reference) | PASS | reference_missing |
| unit | sync.恒定偏移 [0, 1, 7, 60, 1000, -1, -7, -60, -1000] 全部 sample-exact | PASS | measured={0: 0, 1: 1, 7: 7, 60: 60, 1000: 1000, -1: -1, -7: -7, -60: -60, -1000: -1000} ref=0 |
| unit | sync.reference 自身 offset 恒为 0 且不出现在 targets 里 | PASS | {'ok': True, 'reference': 'cam:s0:c0', 'targets': 1, 'applied': False, 'offsets': {'cam:s0:c0': 0, 'rec:s0:c0': 60}, 'er |
| unit | sync.reference 不被写成 SUCCESS (不会自我二次修正) | PASS | written=1 ref=not_processed tgt=success |
| unit | sync.estimate 写入后可由 clear_sync_result 完全撤销 | PASS | not_processed |
| unit | sync.估计不改 channel 身份 / 不写 source metadata | PASS | identity_stable=True |
| unit | sync.reference 同时出现在 targets -> reference_equals_target | PASS | ['reference_equals_target'] |
| unit | sync.重复 target -> sync_duplicate_target | PASS | ['sync_duplicate_target'] |
| unit | sync.unknown reference/target -> sync_channel_not_found | PASS | ['sync_channel_not_found'] |
| unit | sync.reference 未被 selection 保留 -> reference_not_selected | PASS | ['reference_not_selected'] selected=['rec:s0:c0', 'ext:s0:c0'] |
| unit | sync.target 未被 selection 保留 -> target_not_selected | PASS | ['target_not_selected'] |
| unit | sync.被排除的声道不会从原 source 里被偷偷找回 | PASS | present=['cam:s0:c0', 'rec:s0:c0', 'ext:s0:c0'] selected=['rec:s0:c0', 'ext:s0:c0'] |
| unit | sync.48k reference + 44.1k target -> sync_sample_rate_mismatch (不 resample) | PASS | ['sync_sample_rate_mismatch'] |
| unit | sync.采样率未知 -> sync_unsupported_format (不猜采样率) | PASS | ['sync_unsupported_format'] |
| unit | sync.任意一路都能当 reference (A/B/C/D 各当一次, 全部成功) | PASS | {'A:s0:c0': {'A:s0:c0': 0, 'B:s0:c0': 60, 'C:s0:c0': -47, 'D:s0:c0': 83}, 'B:s0:c0': {'B:s0:c0': 0, 'A:s0:c0': -60, 'C:s |
| unit | sync.测量值语义: reference=A 时 B = +60 (B 晚到 60 样本) | PASS | delay(B|A)=60 |
| unit | sync.reference 置换反对称: off(A|B) == -off(B|A) 全对 | PASS | violations=[] |
| unit | sync.reference 置换坐标平移: off(C|B) == off(C|A) - off(B|A) | PASS | violations=[] |
| unit | sync.平移公式两种等价写法给出同一结果 (需求形式已核对) | PASS | off(C|B)=-107  off(C|A)+off(A|B)=-107  off(C|A)-off(B|A)=-107 |
| unit | sync.参考 A: B=+60 / C=-47 / D=+83 (sample-exact) | PASS | {'A:s0:c0': 0, 'B:s0:c0': 60, 'C:s0:c0': -47, 'D:s0:c0': 83} |
| unit | sync.source 排列不影响结果 (channel identity 相同 -> 值完全一致) | PASS | {"A,B,C": {"A:s0:c0": 0, "B:s0:c0": 60, "C:s0:c0": -47}, "C,A,B": {"A:s0:c0": 0, "C:s0:c0": -47, "B:s0:c0": 60}, "B,C,A" |
| unit | sync.首来源/首流不会被隐式当成 reference | PASS | first_source=C offsets={'A:s0:c0': 0, 'C:s0:c0': -47, 'B:s0:c0': 60} |
| unit | sync.跨来源任意方向 (camera/recorder/WAV 互为 reference) | PASS | {'camera:s0:c0->recorder:s0:c1': 75, 'recorder:s0:c1->camera:s0:c0': -75, 'camera:s0:c0->external:s0:c0': -33, 'external |
| unit | sync.同一 stream 内 c0/c1 保持独立 (静音声道不被当成 c1 的结果) | PASS | c0=failed/sync_insufficient_signal c1=75 |
| unit | sync.timeline 前: 4CH 各自停在原始位置 (未对齐) | PASS | starts=[9600, 9660, 9553, 9683] window=(0, 48000) |
| unit | sync.reference=cam:s0:c0: 四声道内容落到同一 timeline 位置 | PASS | starts=[9683, 9683, 9683, 9683] written=3 offsets=[('cam:s0:c0', 0), ('cam:s0:c1', 60), ('cam:s0:c2', -47), ('cam:s0:c3' |
| unit | sync.reference=cam:s0:c0: reference 自身 offset=0 未被二次修正 | PASS | [('cam:s0:c0', 0), ('cam:s0:c1', 60), ('cam:s0:c2', -47), ('cam:s0:c3', 83)] |
| unit | sync.reference=cam:s0:c2: 四声道内容落到同一 timeline 位置 | PASS | starts=[9683, 9683, 9683, 9683] written=3 offsets=[('cam:s0:c0', 47), ('cam:s0:c1', 107), ('cam:s0:c2', 0), ('cam:s0:c3' |
| unit | sync.reference=cam:s0:c2: reference 自身 offset=0 未被二次修正 | PASS | [('cam:s0:c0', 47), ('cam:s0:c1', 107), ('cam:s0:c2', 0), ('cam:s0:c3', 130)] |
| unit | sync.2 声道单流: 每声道独立估计 (2×2CH 的基本单元) | PASS | {'camA:s0:c0': 0, 'camA:s0:c1': 60} |
| unit | sync.4×mono (四条独立流): 任意一路可当 reference | PASS | {'m0:s0:c0': 0, 'm1:s0:c0': 60, 'm2:s0:c0': -47, 'm3:s0:c0': 83} |
| unit | p4a.exec plan=None -> NONE (不推断任何默认值) | PASS | {'path': 'none', 'ok': True, 'channels': 0, 'streams': 0, 'reasons': []} |
| unit | p4a.retain plan=None -> default_plan (-map 0 + -c:a copy 不变) | PASS | audio-retention: default (-map 0 + -c:a copy) |
| unit | p4a.默认规格 arguments() 为空 (默认路径不由本层重拼) | PASS | args=[] streams=0 |
| unit | p4a.plan_has_audio(None) 为 False (无计划 = 无音频决定) | PASS |  |
| unit | p4a.exec 单条完整流 -> STREAM_COPY | PASS | {'path': 'stream_copy', 'ok': True, 'channels': 1, 'streams': 1, 'reasons': []} |
| unit | p4a.retain 整流选择 -> 可执行 -map + -c:a copy | PASS | ['-map', '0:a:0', '-c:a', 'copy'] |
| unit | p4a.retain 2×2CH / 4×mono 的 -map 顺序 = 选择顺序 | PASS | ['-map', '0:a:0', '-map', '0:a:1', '-map', '0:a:2', '-map', '0:a:3', '-c:a', 'copy'] |
| unit | p4a.身份 mono 流每流一个声道 (不塌缩) | PASS | [{'output_stream_index': 0, 'kind': 'copy', 'source_id': 'camera', 'stream_id': 'camera:s1', 'stream_index': 1, 'channel |
| unit | p4a.retain 单流 4CH 整流保留 -> 一条 -map | PASS | ['-map', '0:a:0', '-c:a', 'copy'] |
| unit | p4a.retain 删除 camera:s2 -> 只保留 0/2/3 (顺序不变) | PASS | ['-map', '0:a:0', '-map', '0:a:2', '-map', '0:a:3', '-c:a', 'copy'] |
| unit | p4a.retain 被排除的流不出现在任何 -map 里 | PASS |  |
| unit | p4a.retain reorder [2,0,3,1] -> -map 顺序 = 输出顺序 | PASS | ['-map', '0:a:2', '-map', '0:a:0', '-map', '0:a:3', '-map', '0:a:1', '-c:a', 'copy'] |
| unit | p4a.retain reorder 后身份仍逐项可追溯 (不按位置猜) | PASS | [{'output_stream_index': 0, 'kind': 'copy', 'source_id': 'camera', 'stream_id': 'camera:s3', 'stream_index': 3, 'channel |
| unit | p4a.retain reorder 不产生声道过滤 (整流重排仍是 copy) | PASS |  |
| unit | p4a.exec 单流取部分声道 -> PCM_ROUTE (不是 copy) | PASS | {'path': 'pcm_route', 'ok': True, 'channels': 1, 'streams': 1, 'reasons': []} |
| unit | p4a.retain 部分声道 -> 拒绝伪装成 stream copy | PASS | {'path': 'pcm_route', 'streams': 0, 'copyable': False, 'no_audio': False, 'default': False, 'reasons': ['audio_retention |
| unit | p4a.retain 不可执行的规格 arguments() 直接抛 (不输出错误 argv) | PASS |  |
| unit | p4a.retain PCM 路径不产生任何 -map 且带明确 reason | PASS | packets=0 ids=['camera:s1:c2'] reasons=['audio_retention_channel_filter_unsupported'] |
| unit | p4a.exec 单流内声道重排 -> PCM_ROUTE | PASS | {'path': 'pcm_route', 'ok': True, 'channels': 4, 'streams': 1, 'reasons': []} |
| unit | p4a.retain 声道重排不能用 -map 表达 (完整但非自然顺序) | PASS | {'path': 'pcm_route', 'streams': 0, 'copyable': False, 'no_audio': False, 'default': False, 'reasons': ['audio_retention |
| unit | p4a.exec 混音意图 -> PCM_MIX (与 audio_process 判定同源) | PASS | {'path': 'pcm_mix', 'ok': True, 'channels': 2, 'streams': 1, 'reasons': []} |
| unit | p4a.retain 混音不产生任何 -map (交回 PCM 图) | PASS | {'path': 'pcm_mix', 'streams': 0, 'copyable': False, 'no_audio': False, 'default': False, 'reasons': ['audio_retention_c |
| unit | p4a.MIXING 不是 executable (既有契约未变) | PASS |  |
| unit | p4a.retain 多来源 -> -map 带正确 input_index | PASS | ['-map', '1:a:0', '-map', '0:a:1', '-c:a', 'copy'] |
| unit | p4a.retain 多来源身份保留 source_id (不是 mp4 序号) | PASS |  |
| unit | p4a.retain 全部排除 -> no_audio 且 -an (不是 -map 0) | PASS | {'path': 'none', 'streams': 0, 'copyable': False, 'no_audio': True, 'default': False, 'reasons': ['audio_timeline_invali |
| unit | p4a.exec 无有效映射 -> NONE (不会误判成 copy) | PASS |  |
| unit | p4a.retain 与 AudioTimeline 顺序一致 -> 通过 | PASS |  |
| unit | p4a.retain 与 AudioTimeline 顺序不一致 -> 明确拒绝 | PASS | {'path': 'stream_copy', 'streams': 4, 'copyable': False, 'no_audio': False, 'default': False, 'reasons': ['audio_retenti |
| unit | p4a.模块不 import 任何视频/编码器/容器模块 | PASS | imports=['__future__', 'audio_execution', 'audio_mix', 'audio_models', 'audio_plan', 'audio_process', 'dataclasses', 'en |
| unit | p4a.API 不存在任何视频/编码器参数 | PASS | args=['audio_position', 'channel_ids', 'codec', 'detail', 'input_index', 'location', 'mix_bus', 'operations', 'plan', 'r |
| unit | p4a.模块不构造任何视频 ffmpeg 参数 (只出现音频相关 token) | PASS | consts=['copy', 'audio_retention_source_missing', 'audio_retention_selector_unknown', 'audio_retention_order_mismatch',  |
| unit | p4a.exec 同一条流被拆到不相邻输出位置 -> PCM_ROUTE | PASS | {'path': 'pcm_route', 'ok': True, 'channels': 4, 'streams': 4, 'reasons': []} |
| unit | p4a.retain 流被拆开时拒绝 -map (单 -map 必然带出整条流) | PASS | packets=0 reasons=['audio_retention_channel_filter_unsupported'] |
| unit | p4a.2×2CH 交错顺序确实不是整流 copy (判据生效) | PASS | strategy=channel_filter full_stream_copy=False |
| unit | p4a.所有 record() 的 detail 都是字符串表达式 (报告不崩) | PASS | [] |
| unit | p4b.format 只有 4 个显式格式 (不是 codec framework) | PASS |  |
| unit | p4b.format 映射明确 (encoder/container/suffix/lossless) | PASS | {'aac': ('aac', 'mp4', '.m4a', False), 'opus': ('libopus', 'opus', '.opus', False), 'pcm': ('pcm_s16le', 'wav', '.wav',  |
| unit | p4b.format 只有有损格式接受 bitrate (lossless + bitrate 一律拒绝) | PASS |  |
| unit | p4b.format encoder_codec 是编码器产出的 codec 名 (继承判定用) | PASS |  |
| unit | p4b.format 宽松解析 + 未知值回退默认 (不抛) | PASS |  |
| unit | p4b.format resolve_audio_format 默认 AAC | PASS |  |
| unit | p4b.format 参数字段 = 最小必要集 (无 preset/quality/loudness) | PASS | {'format': 'aac', 'sample_rate': 48000, 'channel_count': 2, 'bitrate': '192k'} |
| unit | p4b.encode timeline 事实 = 48000Hz / 2ch / 48000 frames | PASS |  |
| unit | p4b.encode 格式沿用 timeline 时校验通过 | PASS | [] |
| unit | p4b.encode 采样率不一致 -> 明确拒绝 (绝不偷偷 resample) | PASS | [{'reason': 'audio_encode_sample_rate_mismatch', 'detail': 'requested 44100 Hz but the render is 48000 Hz — resampling i |
| unit | p4b.encode 拒绝理由里点明未实现 resampling | PASS |  |
| unit | p4b.encode 声道数必须来自 AudioTimeline | PASS | [{'reason': 'audio_encode_format_unsupported', 'detail': 'requested 1 channels but the render has 2 — channel count must |
| unit | p4b.encode timeline 无输出声道 -> 拒绝 | PASS | [{'reason': 'audio_encode_no_output', 'detail': 'timeline has no output channel (nothing to encode)'}] |
| unit | p4b.encode 缺少渲染 PCM -> 失败且无 output 对象 | PASS | {'ok': False, 'codec': 'aac', 'reasons': ['audio_encode_no_output']} |
| unit | p4b.encode 参数校验先于执行 (未启动任何进程) | PASS | {'ok': False, 'codec': 'aac', 'reasons': ['audio_encode_sample_rate_mismatch']} |
| unit | p4b.contract EncodedAudioOutput 表达全部必要事实 | PASS | {'codec': 'aac', 'rate': 48000, 'channels': 2, 'frames': 48000, 'delta': 1152} |
| unit | p4b.contract 期望帧数来自 timeline, 实测帧数单独记录 | PASS |  |
| unit | p4b.compose composer 不 import 任何音频算法模块 | PASS | forbidden imports: set() |
| unit | p4b.compose composer 不认识 plan/timeline/mixer/PCM | PASS |  |
| unit | p4b.compose 视频产物缺失 -> 明确拒绝 (无 VIDEO) | PASS | {'ok': False, 'audio_streams': 0, 'reasons': ['output_compose_no_video']} |
| unit | p4b.compose 音频产物缺失 -> 明确拒绝 (无 AUDIO) | PASS | {'ok': False, 'audio_streams': 0, 'reasons': ['output_compose_audio_missing']} |
| unit | p4b.contract 自描述产物 = 一个 -i 输入 (整体引用) | PASS |  |
| unit | p4b.contract 裸流产物的定位字段存在且不被猜 | PASS |  |
| unit | p4b.compose 无 ffprobe 时 probe_container 返回空 (不编造事实) | PASS |  |
| unit | p4b.arch Audio -> Video 内部依赖 0 条 | PASS | [] |
| unit | p4b.arch Video -> Audio 内部依赖 0 条 (新音频域) | PASS | [] |
| unit | p4b.arch 既有 preservation.audio_sync 未被新音频域依赖 | PASS | core/audio_encode.py does not import preservation |
| unit | p4b.arch preservation.audio_sync 未反向依赖 core.audio_* | PASS | preservation/audio_sync.py stays independent |
| unit | p4b.arch Composer 只依赖 AudioOutput/VideoOutput 契约 | PASS | forbidden=set() |
| unit | p4b.arch 音频编码模块的 API 无任何视频参数 | PASS | args=['audio_format', 'chunk_frames', 'cls', 'data', 'default', 'ffmpeg', 'ffprobe', 'keep_intermediate', 'output_dir',  |
| unit | p4b.arch 音频编码模块不 import 编码器/保留管线/硬件批处理 | PASS | [] |
| unit | p4c.derive 派生出 -an (视频产物必须独立于音频) | PASS | ['-movflags', '+use_metadata_tags', '-an', 'out.part.mov'] |
| unit | p4c.derive 去掉全部音频/字幕/数据/附件 codec token | PASS | ['-c:v:0', '-c:v:1'] |
| unit | p4c.derive 去掉 -map 0 (不再全流映射) | PASS |  |
| unit | p4c.derive 视频编码参数逐项不变 (bitstream 因此不变) | PASS | video tokens preserved |
| unit | p4c.derive 输出路径仍在最后 (未被打乱) | PASS |  |
| unit | p4c.derive svtav1 命令同样可派生 | PASS | ['ffmpeg', '-y', '-i', 'in.MP4', '-c:v:0', 'libsvtav1', '-svtav1-params', 'x=y', '-an', 'out.part.mp4'] |
| unit | p4c.derive 已是视频专用的命令原样返回 (幂等) | PASS |  |
| unit | p4c.request 空计划 -> is_empty (不改动选择) | PASS |  |
| unit | p4c.request 默认 encode = aac | PASS |  |
| unit | p4c.request 未知键 -> audio_request_invalid (不静默忽略) | PASS |  |
| unit | p4c.request 未知版本 -> audio_request_version | PASS |  |
| unit | p4c.request 未知 encode 键 -> 报错 | PASS |  |
| unit | p4c.request 未知 format -> 报错 (不是静默回退) | PASS |  |
| unit | p4c.request opus 成为合法格式 (v0.8.0) | PASS |  |
| unit | p4c.request map 与 select 集合不一致 -> 报错 | PASS |  |
| unit | p4c.request map 缺 select -> 报错 (map 只排序, 不增删) | PASS |  |
| unit | p4c.request map 有重复 -> 报错 | PASS |  |
| unit | p4c.request 合法请求解析成功 (select + map 同集合) | PASS | audio-request: select=source:s1:c0,source:s2:c0 map=source:s2:c0,source:s1:c0 encode=flac |
| unit | p4c.request 空请求 -> 计划仍是默认计划 (NONE 的机制保证) | PASS |  |
| unit | p4c.outcome plan=None -> ok 且 applied=False 且不碰文件 | PASS | {'ok': True, 'applied': False, 'path': 'none', 'audio_streams': 0, 'alignment': None, 'codec': None, 'encoded_codecs': [ |
| unit | p4c.arch 编排层不依赖音频内部结构 / 视频内部结构 | PASS | [] |
| unit | p4c.arch 编排层不 import AudioMixer / AudioPCMReader / 编码器 | PASS | import audit |
| unit | p4c.arch 编排层公开 API 不含视频编码参数 | PASS | ['audio_format', 'audio_source', 'cmd', 'composition', 'enabled', 'encoded', 'explicit', 'external', 'ffmpeg', 'ffprobe' |
| unit | p4c.arch 生产入口层不 import 任何 core.audio_* (含函数内 import) | PASS | {'1kt.py': [], 'run.py': [], 'encode.py': [], 'cli.py': [], 'dji_stage.py': [], 'repair_mode.py': []} |
| unit | p4c.arch 生产入口不出现音频域内部类型名 (代码层面, 非注释) | PASS | [] |
| unit | p4c.arch 音频编排只通过 production.output 触达音频 | PASS | run/encode import production.output; 1kt.py launches production.run |
| unit | p4c.doc docs/audio_plan.md 的 JSON 示例全部通过真实 schema 解析 | PASS | 13 blocks, bad=[] |
| unit | p4c.doc 文档覆盖了全部四个可选键 + 选择三件套 | PASS | keys documented |
| unit | v08.fmt 全部 PCM 家族 codec 判为 uncompressed | PASS | ('pcm_s16le', 'pcm_s24le', 'pcm_s32le', 'pcm_f32le', 'pcm_f64le', 'pcm_s24be', 'pcm_u8', 'pcm_s16be', 'pcm_alaw', 'pcm_m |
| unit | v08.fmt 其它 audio codec 判为 compressed (含无损压缩 flac/alac) | PASS | ('aac', 'opus', 'flac', 'mp3', 'vorbis', 'ac3', 'eac3', 'dts', 'alac', 'wma', 'wmav2', 'truehd', 'mp2') |
| unit | v08.fmt 未知/缺失 codec 保守归 compressed (不主动解码重编码) | PASS |  |
| unit | v08.fmt 大小写/空白不影响判定 (ffprobe 名字归一) | PASS |  |
| unit | v08.fmt plan_formats 只报告**参与输出**的来源格式 | PASS | {'cam': <AudioInputFormat.PCM: 'pcm'>, 'rec': <AudioInputFormat.COMPRESSED: 'compressed'>} |
| unit | v08.fmt 同一来源内混装 PCM+compressed -> 整源保守判 compressed | PASS | {'s': <AudioInputFormat.COMPRESSED: 'compressed'>} |
| unit | v08.fmt 被 selection 排除的来源不参与格式判定 | PASS | {'cam': <AudioInputFormat.PCM: 'pcm'>} |
| unit | v08.align PCM + auto -> 默认 ENABLED (§4) | PASS | alignment_default_pcm |
| unit | v08.align PCM 默认不猜 reference (必须显式给) | PASS | ['PCM input: alignment is enabled by default (an explicit reference is still required; none is guessed)'] |
| unit | v08.align PCM 默认不产生任何 warning (不动压缩流) | PASS |  |
| unit | v08.align compressed + auto -> 默认 DISABLED (§4) | PASS | alignment_default_compressed |
| unit | v08.align compressed 默认路径不重编码 (无 warning, 走原流) | PASS |  |
| unit | v08.align enabled + 全 PCM 1CH/2CH/4CH/8CH/12CH -> 允许 (任意 CH 数) | PASS | [(1, True, 'alignment_enabled_pcm'), (2, True, 'alignment_enabled_pcm'), (4, True, 'alignment_enabled_pcm'), (8, True, ' |
| unit | v08.align enabled + 参与的 AAC/Opus -> 显式拒绝 (稳定 reason) | PASS | [('aac', 'alignment_enabled_rejected_non_pcm', True), ('opus', 'alignment_enabled_rejected_non_pcm', True)] |
| unit | v08.align enabled 拒绝时点名非 PCM 流 (stream + codec_name) | PASS | [('aac', [{'stream': 's:s1', 'channel_id': 's:s1:c0', 'codec_name': 'aac'}]), ('opus', [{'stream': 's:s1', 'channel_id': |
| unit | v08.align enabled 拒绝不再走'解码 -> 重编码'链路 (A3: 只允许 PCM) | PASS | [["alignment=enabled is PCM-only: participating stream(s) ['s'] are not PCM -> refusing instead of warning and decoding/ |
| unit | v08.align PCM + compressed 混合 + auto -> DISABLED (compressed 否决) | PASS | alignment_default_mixed {'cam': 'pcm', 'rec': 'compressed'} |
| unit | v08.align 混合 + enabled -> 显式拒绝 (participating-only 点名压缩源) | PASS | {'requested': 'enabled', 'enabled': False, 'reason': 'alignment_enabled_rejected_non_pcm', 'formats': {'cam': 'pcm', 're |
| unit | v08.align enabled + 未参与的压缩流 -> 不拒绝 (participating-only 关键) | PASS | {'requested': 'enabled', 'enabled': True, 'reason': 'alignment_enabled_pcm', 'formats': {'s': 'pcm'}, 'requires_decode': |
| unit | v08.align participating_formats 只统计参与声道引用的流 | PASS | {'s': <AudioInputFormat.PCM: 'pcm'>} vs {'s': <AudioInputFormat.COMPRESSED: 'compressed'>} |
| unit | v08.align auto 旧口径不变 (来源级保守: 未参与压缩流仍否决 auto) | PASS | alignment_default_compressed |
| unit | v08.align enabled 显式 channel_ids 也只检查参与的声道 | PASS | {'requested': 'enabled', 'enabled': True, 'reason': 'alignment_enabled_pcm', 'formats': {'cam': 'pcm'}, 'requires_decode |
| unit | v08.align auto 决策字典字段/取值与旧版一致 (无 refused 新字段) | PASS | {'requested': 'auto', 'enabled': False, 'reason': 'alignment_default_compressed', 'formats': {'s': 'compressed'}, 'requi |
| unit | v08.align disabled 决策字典字段/取值与旧版一致 | PASS | {'requested': 'disabled', 'enabled': False, 'reason': 'alignment_disabled_by_request', 'formats': {'s': 'pcm'}, 'require |
| unit | v08.align disabled -> 不估计不应用 (显式关闭优先) | PASS |  |
| unit | v08.align 策略值宽松解析 (字符串 -> 枚举), 未知值不猜 | PASS |  |
| unit | v08.align 空计划 -> 无事可做 (不是错误) | PASS |  |
| unit | v08.align enabled + 空计划同样不是拒绝 (没有参与流) | PASS |  |
| unit | v08.align 执行层 enabled + AAC -> outcome 明确失败 + 稳定错误码 | PASS | [{'reason': 'alignment_enabled_rejected_non_pcm', 'detail': 'AUDIO PLAN REJECTED: alignment=enabled is PCM-only (partici |
| unit | v08.align 拒绝发生在 estimate/decode 之前 (estimate_sync 未被调用) | PASS | estimate_calls=[] plan=None |
| unit | v08.align 拒绝先于 reference 检查 (缺 reference 也先报非 PCM) | PASS | [{'reason': 'alignment_enabled_rejected_non_pcm', 'detail': 'AUDIO PLAN REJECTED: alignment=enabled is PCM-only (partici |
| unit | v08.align auto + compressed 执行层旧行为不变 (跳过不是报错) | PASS | {'decision': {'requested': 'auto', 'enabled': False, 'reason': 'alignment_default_compressed', 'formats': {'s': 'compres |
| unit | v08.align 生产编排: 拒绝 -> outcome.ok=False + 同一稳定错误码 | PASS | {'ok': False, 'applied': False, 'path': 'none', 'audio_streams': 0, 'alignment': 'alignment_enabled_rejected_non_pcm', ' |
| unit | v08.align 生产编排: 拒绝不产出半成品 (目标文件未创建) | PASS | exists=False |
| unit | v08.codec PCM 输入默认输出 PCM (§6: 不自动 PCM -> AAC) | PASS | {'codec': 'pcm', 'bitrate': '', 'codec_origin': 'source', 'bitrate_origin': 'none', 'reasons': []} |
| unit | v08.codec AAC 输入默认保持 AAC (§7) | PASS | {'codec': 'aac', 'bitrate': '192k', 'codec_origin': 'source', 'bitrate_origin': 'source', 'reasons': []} |
| unit | v08.codec Opus 输入默认保持 Opus (§35) | PASS | {'codec': 'opus', 'bitrate': '128k', 'codec_origin': 'source', 'bitrate_origin': 'source', 'reasons': []} |
| unit | v08.codec source AAC 192k + manual AAC 128k -> AAC 128k (§8) | PASS | {'codec': 'aac', 'bitrate': '128k', 'codec_origin': 'manual', 'bitrate_origin': 'manual', 'reasons': []} |
| unit | v08.codec source AAC 192k + manual Opus 96k -> Opus 96k (§8) | PASS | {'codec': 'opus', 'bitrate': '96k', 'codec_origin': 'manual', 'bitrate_origin': 'manual', 'reasons': []} |
| unit | v08.codec source Opus 128k + 无覆盖 -> Opus 128k (bitrate 继承) | PASS | {'codec': 'opus', 'bitrate': '128k', 'codec_origin': 'source', 'bitrate_origin': 'source', 'reasons': []} |
| unit | v08.codec AAC 输入默认继承 192k (source-derived bitrate) | PASS | {'codec': 'aac', 'bitrate': '192k', 'codec_origin': 'source', 'bitrate_origin': 'source', 'reasons': []} |
| unit | v08.codec 手动换 codec 且未指定 bitrate -> 不搬运原码率 | PASS | {'codec': 'opus', 'bitrate': '', 'codec_origin': 'manual', 'bitrate_origin': 'none', 'reasons': []} |
| unit | v08.codec 表里没有的 codec -> encoder default + warning (不静默) | PASS | {'codec': 'aac', 'bitrate': '', 'codec_origin': 'encoder_default', 'bitrate_origin': 'none', 'reasons': []} ["audio_form |
| unit | v08.codec bitrate 格式化: 整千用 k, 否则保留精确值 | PASS |  |
| unit | v08.codec PCM 显式指定 bitrate -> 明确拒绝 (§10) | PASS | {'codec': 'pcm', 'bitrate': '128k', 'codec_origin': 'manual', 'bitrate_origin': 'manual', 'reasons': ['audio_format_bitr |
| unit | v08.codec FLAC (lossless) 带 bitrate 同样拒绝 | PASS |  |
| unit | v08.codec PCM -> AAC 128k 允许 (§10 显式转换) | PASS | {'codec': 'aac', 'bitrate': '128k', 'codec_origin': 'manual', 'bitrate_origin': 'manual', 'reasons': []} |
| unit | v08.map 策略解析不改变输出身份/顺序 (§13) | PASS | ['s:s1:c0', 's:s2:c0', 's:s3:c0', 's:s4:c0'] |
| unit | v08.arch 策略层不依赖 DSP / 视频内部实现 | PASS | [] |
| unit | v08.arch 策略层不拼 argv / 不起进程 (纯函数) | PASS | no subprocess in policy modules |
| unit | v08.arch 策略层公开 API 不含视频编码参数 | PASS | argument audit |
| unit | v08.arch 生产入口层不 import 任何 core.audio_* (含函数内) | PASS | {'1kt.py': [], 'run.py': [], 'encode.py': [], 'cli.py': []} |
| unit | v08.arch 音频编排只通过 production.output 触达音频 | PASS |  |
| unit | v08.ext video_stem 取文件名主干 | PASS |  |
| unit | v08.ext 允许的候选: 精确主干 / `-` / `_` 后缀 (含大小写差异) | PASS | ['CLIP001.WAV', 'clip001-02.wav', 'clip001-rec.wav', 'clip001.wav', 'clip001_01.wav', 'clip001_audio.wav'] |
| unit | v08.ext 不允许的候选: 主干后第一个字符既非结束也非 `-`/`_` | PASS | ['A7M5_001.wav', 'clip00.wav', 'clip0012.wav', 'clip001a.wav', 'clip001abc.wav', 'random_clip001.wav'] |
| unit | v08.ext 文件名首尾空白被归一 (Windows 允许但这种写法很常见) | PASS | ' clip001.wav' 仍算候选 |
| unit | v08.ext remainder 就是分隔符起的那一段 (可读, 不猜语义) | PASS |  |
| unit | v08.ext natural sort: 数字段按数值 (audio1 < audio2 < audio10) | PASS |  |
| unit | v08.ext 字母顺序大小写无关 (clip-A = clip-a < clip-B) | PASS |  |
| unit | v08.ext 只扫描视频所在目录, 且只考虑音频扩展名 | PASS | scanned=['clip001-10.wav', 'clip001-rec.wav', 'clip001.opus', 'clip001.wav', 'clip0012.wav', 'clip001_001.wav', 'clip001 |
| unit | v08.ext 多候选**全部纳入** (不是只挑一个) | PASS | ['clip001.opus', 'clip001.wav', 'clip001_001.wav', 'clip001_01.wav', 'clip001_1.wav', 'clip001_02.wav', 'clip001-10.wav' |
| unit | v08.ext 排序 = rank(0 精确主干 / 1 数字序号 / 2 其它后缀) + natural | PASS | [('clip001.opus', 0, None), ('clip001.wav', 0, None), ('clip001_001.wav', 1, 1), ('clip001_01.wav', 1, 1), ('clip001_1.w |
| unit | v08.ext 前导零归一化: _1 / _001 / _01 的序号都是 1 | PASS | [('clip001.opus', None), ('clip001.wav', None), ('clip001_001.wav', 1), ('clip001_01.wav', 1), ('clip001_1.wav', 1), ('c |
| unit | v08.ext 归一化后相同序号仍是**不同候选** (没有被当成同一个) | PASS |  |
| unit | v08.ext tie-break 是确定性的 (与文件系统枚举顺序无关) | PASS | ['clip001.opus', 'clip001.wav', 'clip001_001.wav', 'clip001_01.wav', 'clip001_1.wav', 'clip001_02.wav', 'clip001-10.wav' |
| unit | v08.ext 不匹配的文件被排除 (clip001abc / clip0012 / clip002) | PASS | ['clip001.opus', 'clip001.wav', 'clip001_001.wav', 'clip001_01.wav', 'clip001_1.wav', 'clip001_02.wav', 'clip001-10.wav' |
| unit | v08.ext 没有候选 -> **不报错**, 继续用视频自己的音频 (§30) | PASS | {'stem': 'videoclip', 'candidates': [], 'scanned': 0, 'reasons': []} |
| unit | v08.ext 外挂来源身份 = 带扩展名的文件名 (同名不同格式不碰撞) | PASS |  |
| unit | v08.ext 扩展名只影响读取方式, 不改变模型 | PASS |  |
| unit | v08.ext 外挂音频追加在原视频音频**之后** (不是替换) (§29) | PASS | ['cam:s1:c0', 'cam:s1:c1', 'clip001.wav:s1:c0'] |
| unit | v08.ext 同一个来源不得被追加两次 (来源身份不碰撞) | PASS |  |
| unit | v08.ext Case A: independent + 4CH -> 4 × mono (§36) | PASS | {'mapping': 'independent', 'streams': 4, 'channels': [1, 1, 1, 1], 'reasons': []} |
| unit | v08.ext Case B: 2CH grouped + 4CH -> 2 × stereo (§36) | PASS | {'mapping': 'grouped(2)', 'streams': 2, 'channels': [2, 2], 'reasons': []} |
| unit | v08.ext Case D: independent + 3CH -> 3 × mono (§36) | PASS | {'mapping': 'independent', 'streams': 3, 'channels': [1, 1, 1], 'reasons': []} |
| unit | v08.ext 奇数剩余: 2CH grouped + 3CH -> 2CH + 1CH (§37) | PASS | {'mapping': 'grouped(2)', 'streams': 2, 'channels': [2, 1], 'reasons': []} |
| unit | v08.ext Case C: 2CH grouped + 6CH -> 3 × stereo (§36) | PASS | {'mapping': 'grouped(2)', 'streams': 3, 'channels': [2, 2, 2], 'reasons': []} |
| unit | v08.ext 2CH grouped + 8CH -> 4 × stereo (§25, 不允许塌成 1×8CH) | PASS | {'mapping': 'grouped(2)', 'streams': 4, 'channels': [2, 2, 2, 2], 'reasons': []} |
| unit | v08.ext 任何 mapping 下每个声道都恰好进入一条输出流 (§38) | PASS | 1/2/3/5/7/8 ch × 4 模式 全部守恒 |
| unit | v08.ext 4 个单声道文件 + 2CH grouped -> A+B, C+D (§24) | PASS | {'mapping': 'grouped(2)', 'streams': 2, 'channels': [2, 2], 'reasons': []} |
| unit | v08.ext 默认 (input source mapping) 跟随每条流: 4 × mono (§22) | PASS | {'mapping': 'source', 'streams': 4, 'channels': [1, 1, 1, 1], 'reasons': []} default_origin=source |
| unit | v08.ext 主来源输出结构不被 mapping 策略改变 (§12/§13) | PASS | [['cam:s1:c0', 'cam:s1:c1', 'cam:s1:c2', 'cam:s1:c3']] |
| unit | v08.ext 非法 mapping 策略一律报错 (含理由) | PASS | [] |
| unit | v08.ext 默认策略 = 跟随输入来源结构 (manual > source > default) | PASS |  |
| unit | v08.ext 每组渲染用既有 AudioPlanner 建子计划 (原计划不被改) | PASS | ['ext4.wav:s1:c0', 'ext4.wav:s1:c1'] / ['ext4.wav:s1:c0', 'ext4.wav:s1:c1', 'ext4.wav:s1:c2', 'ext4.wav:s1:c3'] |
| unit | v08.ext 外挂音频不绕过 AudioPlan 直接拼 -map (§28) | PASS | ingest 只产出 AudioSource / AudioStream, argv 由编排层生成 |
| unit | v08.ext 发现层不依赖 DSP / 视频内部实现 | PASS | [] |
| unit | v08.ext 没有第二套模型 (ExternalAudioPlan/Track/Channel 不存在) | PASS | no parallel model |
| unit | v08.ext 外挂身份来自既有 AudioSource (不是第二套身份) | PASS | uses core.audio_models.AudioSource |
| unit | v08hw.handoff 视频侧接手契约只有视频侧概念 (无音频词汇) | PASS | ['file_logger', 'output', 'source', 'video', 'work_dir'] |
| unit | v08hw.handoff 返回契约 = (ok, applied, detail, errors) 四个通用字段 | PASS | ['applied', 'detail', 'errors', 'ok'] |
| unit | v08hw.handoff 默认=未接手 (ok/not applied, 不改变任何路径) | PASS |  |
| unit | v08hw.handoff 经典硬件编码接受可选接手方 (默认 None) | PASS |  |
| unit | v08hw.handoff BatchCtx 携带该字段且默认关闭 | PASS |  |
| unit | v08hw.refuse Sony/DJI 素材 + 计划 -> 明确拒绝 (带原因) | PASS | the explicit audio plan is not implemented on the Sony preservation path; run this file without --audio-plan or use the  |
| unit | v08hw.refuse 普通素材 + 计划 -> 不拒绝 (硬件路径正常支持) | PASS |  |
| unit | v08hw.refuse 没有计划时 Sony/DJI 一律不拒绝 (既有路径零改动) | PASS |  |
| unit | v08hw.arch NVENC/QSV/硬件解码/批量层 import 音频域 = 0 | PASS | {} |
| unit | v08hw.arch 硬件侧**代码**里不出现音频域内部类型名 (注释/文档字符串不算越界) | PASS | {} |
| unit | v08hw.arch 生产入口不 import 任何 core.audio_* (含函数内) | PASS | 1kt=['production.dji_stage', 'production.run'] production={'run.py': ['production.cli', 'production.dji_stage', 'product |
| unit | v08hw.arch 生产入口只通过 production.output 触达音频 | PASS | run=['production.cli', 'production.dji_stage', 'production.encode', 'production.repair_mode', 'production.output'] encod |
| unit | v08hw.arch 1kt.py 是 thin launcher (实现不在入口文件里) | PASS | entry_lines=95 |
| unit | v08hw.arch 音频域不反向 import 视频后端实现 | PASS | [] |
| unit | v08hw.parity 生产入口只有一个 produce_audio_output 调用点 (软硬件共用, 不复制音频逻辑) | PASS | call sites=['encode.py'] |
| unit | v08hw.parity 硬件接手钩子与软件路径调用同一个编排函数 | PASS | apply occurrences=3 handoff_at=14223 |
| unit | v08hw.order 接手方拿到的是**视频产物** + 目标路径 + 工作目录 | PASS |  |
| unit | v08hw.cli v0.8.0 的 CLI 参数一个都没少 (仍含 --audio-plan) | PASS | missing: [] |
| unit | v08hw.cli 旧透明开关 --channel-sync-transparent 已移除 (不是别名) | PASS | still present: False |
| unit | v08hw.cli 除 P4.6/P4.12 的 opt-in 与本阶段新增外, 没有其它参数 | PASS | unexpected: [] |
| unit | v08hw.cli 输出格式覆盖参数存在且默认不指定 | PASS |  |
| unit | v08hw.cli v0.8.8 归档修复模式已合入主程序 (--repair + 修复选项) | PASS |  |
| unit | v08hw.cli v0.9.14 DJI 分段连接开关存在且默认关闭 (--dji-join) | PASS | at=14796 block='"--dji-join",\n        action="store_true",\n        default=False,\n        help=(' |
| unit | v08hw.cli --dji-join 真正分派到 core.dji_join (输入集替换) | PASS |  |
| unit | v08hw.cli --repair 实际分派到 archive_repair.run_repair (不是空开关) | PASS |  |
| unit | v08hw.cli 旧硬解开关已移除 (不是保留为别名) | PASS | still present: [] |
| unit | v08hw.cli --no-metadata 已加入 (元数据策略, 非解码开关) | PASS |  |
| unit | v08hw.cli P4.6 的三个参数就是时变 opt-in, 且默认关闭 | PASS | present: ['--channel-sync-tv', '--channel-sync-tv-coordinate', '--channel-sync-tv-policy'] |
| unit | v08hw.cli P4.12 的分组锚点参数存在, 且默认关闭 (default=None) | PASS | present: ['--channel-sync-accurate', '--channel-sync-group-threshold', '--channel-sync-groups'] |
| unit | v08hw.cli v0.8.7 的精确模式参数存在, 且默认关闭 (default=None) | PASS | at=8838 |
| unit | av1.caps nvenc 解析 | PASS | av1=CodecCaps(bit10=True, csp_422=False, csp_444=False, bit10_422=False) |
| unit | av1.caps qsv FF 解析 | PASS | av1=CodecCaps(bit10=True, csp_422=False, csp_444=False, bit10_422=False) |
| unit | av1.plan 422/10 恒转 420 | PASS |  |
| unit | av1.plan 420/10 无降级 | PASS |  |
| unit | av1.nvenc_av1.json 四档完整 | PASS | tiers=['FAST', 'HQ', 'SMALL', 'UHQ'] |
| unit | av1.nvenc_av1.json.UHQ qvbr+profile=high | PASS |  |
| unit | av1.nvenc_av1.json.HQ qvbr+profile=high | PASS |  |
| unit | av1.nvenc_av1.json.SMALL qvbr+profile=high | PASS |  |
| unit | av1.nvenc_av1.json.FAST qvbr+profile=high | PASS |  |
| unit | av1.qsv_av1.json 四档完整 | PASS | tiers=['FAST', 'HQ', 'SMALL', 'UHQ'] |
| unit | av1.qsv_av1.json.UHQ FF+icq | PASS |  |
| unit | av1.qsv_av1.json.HQ FF+icq | PASS |  |
| unit | av1.qsv_av1.json.SMALL FF+icq | PASS |  |
| unit | av1.qsv_av1.json.FAST FF+icq | PASS |  |
| unit | av1.svtav1.json 加载+四档 | PASS | cfg=ok |
| unit | av1.svtav1.UHQ tune0+crf+preset | PASS |  |
| unit | av1.svtav1.HQ tune0+crf+preset | PASS |  |
| unit | av1.svtav1.SMALL tune0+crf+preset | PASS |  |
| unit | av1.svtav1.FAST tune0+crf+preset | PASS |  |
| unit | av1.svtav1 param map 关键键 | PASS | map=['ac_bias', 'aq_mode', 'enable_cdef', 'enable_dlf', 'enable_overlays']... |
| unit | av1.svtav1 bool 格式 | PASS |  |
| unit | av1.svtav1 FR* 格式 | PASS |  |
| unit | av1.svtav1 pix_fmt 420/10 统一（含 8-bit 源） | PASS | 422->yuv420p10le 8bit420->yuv420p10le |
| unit | av1.svtav1 build_video_command | PASS | mbr=50000 keyint=300 lookahead=60 |
| unit | v062.preset 大小写 HQ -> hq | PASS | got=hq |
| unit | v062.preset 大小写 hq -> hq | PASS | got=hq |
| unit | v062.preset 大小写 Hq -> hq | PASS | got=hq |
| unit | v062.preset 大小写 uhq -> uhq | PASS | got=uhq |
| unit | v062.preset 大小写 FAST -> fast | PASS | got=fast |
| unit | v062.--preset all 已移除 (不再接受) | PASS | argparse rejected 'all' as expected |
| unit | v062.encoder 大小写 NVENC -> nvenc | PASS |  |
| unit | v062.check 大小写 FULL -> full | PASS |  |
| unit | v062.log-level 大小写 DEBUG -> debug | PASS |  |
| unit | v062.autoselect 顺序 = NVENC -> QSV | PASS | ('nvenc', 'qsv') |
| unit | v062.autoselect 兜底 = x265 | PASS |  |
| unit | v062.autoselect 不含 AV1 (不静默改编码格式) | PASS |  |
| unit | v062.resolve_default_backend 现在总是探测硬件 | PASS | probe log=['  autoselect: nvenc available (device=NVIDIA GeForce RTX 5070 Laptop GPU)', '  autoselect: qsv available (de |
| unit | v062.兜底只在一无可用硬件时才发生 | PASS | got=nvenc |
| unit | v062.--encoder x265 被解析为显式选择 | PASS |  |
| unit | v062.--encoder qsv 被解析为显式选择 | PASS |  |
| unit | v062.--encoder nvenc 被解析为显式选择 | PASS |  |
| unit | v062.--encoder svtav1 被解析为显式选择 | PASS |  |
| unit | v062.--jobs 默认 = auto (硬件优先下的合理默认并发) | PASS | got=auto |
| unit | v062.multihw 与 --encoder 是硬冲突 | PASS | conflict check present |
| unit | v062.multihw 无可用硬件时报错且不回退 x265 | PASS | hard-fail on no hardware |
| unit | v062.resolve_log_level 映射 | PASS | error/warn/info/debug/None/WARN |
| unit | v062.total.log 收 INFO 及以上 | PASS | 3 lines |
| unit | v062.warn.log 只收 WARNING 及以上 | PASS | 2 lines |
| unit | v062.error.log 只收 ERROR | PASS | 1 lines |
| unit | v062.info 级不建 debug.log | PASS |  |
| unit | v062.debug 级建 debug.log 且收 DEBUG | PASS |  |
| unit | v062.--log-level error 时 total.log 不收 INFO | PASS | 5 lines (INFO-X=True INFO-Z=False) |
| toolchain | tool.ffprobe 可用 | PASS |  |
| toolchain | tool.ffmpeg 可用 | PASS |  |
| toolchain | tool.ffmpeg 项目自带 (tools/) | PASS | ffmpeg=F:\1KeyTranscoder\tools\ffmpeg.exe |
| toolchain | tool.ffmpeg libsvtav1 编码器 | PASS |  |
| toolchain | tool.ffmpeg libvmaf 滤波器 | PASS |  |
| toolchain | tool.NVEncC 版本 | PASS | NVEncC (x64) 9.31 (r4047) by rigaya, Aug  8 2026 12:55:12 (VC 1944/Win)
  [NVENC |
| toolchain | tool.QSVEncC 版本 | PASS | QSVEncC (x64) 8.26 (r4504) by rigaya, Aug  8 2026 12:17:31 (VC 1944/Win)
 Intel |
| toolchain | caps.nvenc 实机探测 | PASS | device=NVIDIA GeForce RTX 5070 Laptop GPU |
| toolchain | caps.nvenc 实机 10bit/422 | PASS | CodecCaps(bit10=True, csp_422=True, csp_444=True, bit10_422=True) |
| toolchain | caps.qsv 实机探测 | PASS | device=Intel Arc 140T GPU (16GB) |
| toolchain | caps.qsv 实机 10bit | PASS |  |
| toolchain | flags.nvenc 色彩/软解旗标 | PASS | missing=[] |
| toolchain | flags.qsv 色彩/质量旗标 | PASS | missing=[] |
| toolchain | tool.GPAC 版本 | PASS |  |
| toolchain | tool.Gyroflow 探测 | PASS | gyro=D:\Gyroflow-windows64\Gyroflow.exe |
| toolchain | nrtm_跳过 (本布局无 testsets 素材) | PASS | release-package layout — covered by L3 in-repo |
| toolchain | ffmpeg 多音轨: 归一后全部 flags=7 / alt=0, 音轨数不变 | PASS | before=[(1, 3, 1), (2, 2, 1)] descs=['track 1 (soun): tkhd flags 3 -> 7, alternate_group 1 -> 0', 'track 2 (soun): tkhd  |
| toolchain | ffmpeg 多音轨: tkhd 补丁不动音频 payload | PASS | 36ba38181a5b65310e1f7e54f43d86b7ae870eecb6f1e556dc04113d686d == 36ba38181a5b65310e1f7e54f43d86b7ae870eecb6f1e556dc04113d |
| toolchain | MP4Box 多音轨: 归一后全部 flags=7 / alt=0, 音轨数不变 | PASS | descs=['track 1 (soun): tkhd flags 7 -> 7, alternate_group 1 -> 0', 'track 2 (soun): tkhd flags 7 -> 7, alternate_group  |
| toolchain | djipol-l2: Action 样本可用 | FAIL | no sample file found |
| toolchain | dji-l2 20261114: 检出 3 个分段组 | PASS | got=3 groups=['DJI_20261114212755_0006_D__0007_joined', 'DJI_20261114225416_0009_D__0010_joined', 'DJI_20261115001121_00 |
| toolchain | dji-l2 20261114: 独立文件 2 个 | PASS | got=2 |
| toolchain | dji-l2 20261114: 覆盖 6 个分段 | PASS | got=6 |
| toolchain | dji-l2 20261114: 每组均 >=2 段且时长为正 | PASS | [2, 2, 2] |
| toolchain | dji-l2 20261114: 组名前缀来自首段 | PASS |  |
| toolchain | dji-l2 20261115: 检出 4 个分段组 | PASS | got=4 groups=['DJI_20261115113907_0015_D__0018_joined', 'DJI_20261115130923_0019_D__0020_joined', 'DJI_20261115143304_00 |
| toolchain | dji-l2 20261115: 独立文件 2 个 | PASS | got=2 |
| toolchain | dji-l2 20261115: 覆盖 11 个分段 | PASS | got=11 |
| toolchain | dji-l2 20261115: 每组均 >=2 段且时长为正 | PASS | [4, 2, 3, 2] |
| toolchain | dji-l2 20261115: 组名前缀来自首段 | PASS |  |
| full | pipeline (异常) | FAIL | FileNotFoundError: [Errno 2] No such file or directory: 'F:\\1KeyTranscoder\\testsets\\a7m4_4k30p_264_hi422p_xavcs\\C903 |
| full | l3.container_合成输入就绪 | FAIL | missing F:\1KeyTranscoder\work\autotest\in\classic\classic_test.MP4 |
| full | l3.audio.4CH 真实探测 1 stream / 4 channel | PASS | [{'stream_index': 0, 'audio_position': 0, 'codec_name': 'pcm_s24le', 'channel_count': 4, 'channel_layout': '4.0', 'layou |
| full | l3.audio.4CH 单通道选择可用 (不塌缩) | PASS |  |
| full | l3.audio.4CH 单流按 4 个独立声道参与自动对齐 (决策 A) | PASS |  |
| full | l3.audio.4CH 单流展开为 4 个 ChannelRef (同一 stream) | PASS |  |
| full | l3.audio.4CH plan 默认全选 + 保留原始 | PASS |  |
| full | l3.audio.4×mono 真实探测 4 stream / 4 channel | PASS | [{'stream_index': 0, 'audio_position': 0, 'codec_name': 'pcm_s24le', 'channel_count': 1, 'channel_layout': '', 'layout_s |
| full | l3.audio.4×mono audio_position 与容器 index 一致 | PASS |  |
| full | l3.audio.4×mono eligible_audio 仍判可对齐 (生产判定一致) | PASS |  |
| full | l3.audio.4×mono 4 track 各 1 channel | PASS |  |
| full | l3.audio.同步报告按音频序号回填 4 条 track | PASS | [0.0, 100.0, 200.0, 300.0] |
| full | l3.audio.同步后身份仍可追溯原始 stream/channel | PASS |  |
| full | l3.audio.2×stereo 真实探测 2 stream / 4 channel | PASS |  |
| full | l3.audio.2×stereo 布局名可用或安全退化 | PASS | ['layout', 'layout'] |
| full | l3.audio.2×stereo 共 4 声道 -> 自动对齐 (决策 A) | PASS |  |
| full | l3.audio.单条 stereo 流 (2 声道) 不自动对齐 (决策 A) | PASS | channel_count_out_of_range: 2 (<min: 默认不做对齐) |
| full | l3.audio.真实 A7M5 4×mono 素材建模 (layout 缺失不丢流) | FAIL | testsets A7M5 4CH 素材不存在 |
| full | l3.audio2.外挂 WAV fixture 生成 (mono/stereo/4CH) | PASS |  |
| full | l3.audio2.真实 WAV 建模 (mono/stereo/4CH) | PASS | [[{'stream_index': 0, 'audio_position': 0, 'codec_name': 'pcm_s24le', 'channel_count': 1, 'channel_layout': 'mono', 'lay |
| full | l3.audio2.WAV 时间轴独立 (不与主容器共用) | PASS |  |
| full | l3.audio2.真实 A7M5 + 外挂 WAV 组成多来源计划 | FAIL | testsets A7M5 4CH 素材不存在 |
| full | l3.p3a.真实 A7M5 素材存在 | FAIL | testsets 素材不存在 |
| full | l3.p3b.真实 A7M5 素材存在 | FAIL | testsets 素材不存在 |
| full | l3.sync.真实 A7M5 素材存在 | FAIL | testsets 素材不存在 |
| full | l3.p1_numpy_可用 | PASS |  |
| full | l3.C15-18_合成输入就绪 | PASS | a=True b=True c=True |
| full | l3.C15_sync_partial_报告 | PASS | status=applied scope=partial anchor=1 |
| full | l3.C15_sync_partial_决策 | PASS | {"0": {"stream": 0, "delay_ms": null, "delay_samples": null, "confidence": 0.0, "polarity": 1, "drift_ppm": 0.0, "consta |
| full | l3.C15_sync_partial_输出复测 | PASS | status=already_aligned n_audio=4 rows={"0": {"stream": 0, "delay_ms": null, "delay_samples": null, "confidence": 0.0, "p |
| full | l3.C16_对抗_中途跳变 | PASS | status=time_varying_failed rows={"0": {"stream": 0, "delay_ms": 0.0, "delay_samples": 0.0, "confidence": 1.0, "polarity" |
| full | l3.C17_remux_generic_视频_stream_copy | PASS | src=461b4ae4c51a899d92def669f831983d dst=461b4ae4c51a899d92def669f831983d |
| full | l3.C17_remux_generic_untouched轨原样 | PASS | ch1 hash equal=True |
| full | l3.C17_remux_generic_同步效果 | PASS | status=already_aligned n_audio=4 rows={"0": {"stream": 0, "delay_ms": null, "delay_samples": null, "confidence": 0.0, "p |
| full | l3.C17_remux_generic_报告与keep-work | PASS | remux={"mode": "generic", "kind": "generic", "source_bytes": 7164562, "output_bytes": 7160838, "saved_bytes": 3724, "sav |
| full | l3.C18_remux_aligned_视频_streamhash一致 | PASS | src=c31a68f07892b31282c2be952c6a3c86 dst=c31a68f07892b31282c2be952c6a3c86 |
| full | l3.C18_remux_aligned_音频按预期 (无替换, payload 逐字节一致) | PASS | audio_hashes_equal=True audio=4 |
| full | l3.C18_remux_aligned_仍重建容器 (不再字节拷贝) | PASS | sha_equal=False |
| full | l3.C18_remux_generic_忽略_no_metadata (非音视频轨保留) | PASS | types=['audio', 'audio', 'audio', 'audio', 'video', 'subtitle'] kind=generic |
| full | l3.C18_remux_aligned_同步终态 already_aligned | PASS | status=already_aligned sync=already_aligned replaced=False |
| full | l3.C18_remux_aligned_默认失败重试为 0 次 (attempt=1) | PASS | attempt=1 |
| full | l3.C19_确定性_JSON字节一致 | PASS | equal=True |
| full | l3.C20_性能_10min4ch48k_全流程 | PASS | status=applied total=40.4s |
| full | l3.C20_内存_RSS<512MB | PASS | delta=56MB |
| full | l3.C21_non_finite轨_untouched | PASS | status=applied rows={"0": {"stream": 0, "delay_ms": null, "delay_samples": null, "confidence": 0.0, "polarity": 1, "drif |
| full | l3.C22_过短轨_untouched | PASS | status=applied rows={"0": {"stream": 0, "delay_ms": null, "delay_samples": null, "confidence": 0.0, "polarity": 1, "drif |
| full | l3.C23_remux_非资格_仍重建容器_原音频 | PASS | video_equal=True audio_equal=True sync=not_eligible replaced=False |
| full | l3.C23_remux_纯音频无视频轨_明确失败 (不再原样拷贝) | PASS | rc=1 failed=1 tail=on rate=1.94 files/s -> next slots=2
2026-11-28 01:38:16 | INFO | channel-sync summary | not_eligible |
| full | l3.C24_低SNR轨_untouched | PASS | status=applied rows={"0": {"stream": 0, "delay_ms": 6.25, "delay_samples": 300.0, "confidence": 0.901, "polarity": 1, "d |
| full | l3.C25_无健康锚点_measure_failed | PASS | status=measure_failed detail=no_valid_anchor: 候选 CH1,CH2,CH3,CH4 与全部健康轨均不相关 |
| full | l3.C26_复检失败_整文件时变后备 | PASS | status=time_varying_failed rows={"0": {"stream": 0, "delay_ms": 6.25, "delay_samples": 300.0, "confidence": 0.885, "pola |
| full | l3.p1_algo_numpy_可用 | PASS |  |
| full | l3.C27_负延迟_shift负数 | PASS | status=applied rows={"0": {"stream": 0, "delay_ms": -18.75, "delay_samples": -900.0, "confidence": 0.889, "polarity": 1, |
| full | l3.C27_负延迟_修正轨已对齐 | PASS | residual=0.00 samples conf=0.89 |
| full | l3.C28_96kHz_整数延迟 | PASS | status=applied rows={"0": {"stream": 0, "delay_ms": 3.125, "delay_samples": 300.0, "confidence": 0.881, "polarity": 1, " |
| full | l3.C29_s32le_f64管线 | PASS | status=applied rows={"0": {"stream": 0, "delay_ms": 6.25, "delay_samples": 300.0, "confidence": 0.894, "polarity": 1, "d |
| full | l3.C30_f32le超0dBFS_不钳位样本不变 | PASS | status=applied peak_src=1.65 values_exact=True |
| full | l3.C31_近窗缘_宽窗采纳修正 | PASS | status=applied rows={"0": {"stream": 0, "delay_ms": 6.25, "delay_samples": 300.0, "confidence": 0.887, "polarity": 1, "d |
| full | l3.C32_稀疏语音_证据门不足时明确失败 | PASS | status=measure_failed rows={"0": {"stream": 0, "delay_ms": 6.25, "delay_samples": 300.0, "confidence": 0.881, "polarity" |
| full | l3.p4a.素材形态 = 1 video + 4 audio, 容器 index 与音频序号错开 | PASS | [(1, 'pcm_s16le'), (2, 'pcm_s16le'), (3, 'pcm_s16le'), (4, 'pcm_s16le')] |
| full | l3.p4a.真实探测 audio_position 0..3 与 stream_index 1..4 分离 | PASS | [(1, 0), (2, 1), (3, 2), (4, 3)] |
| full | l3.p4a.真实素材整流选择 -> STREAM_COPY | PASS | {'path': 'stream_copy', 'ok': True, 'channels': 4, 'streams': 4, 'reasons': []} |
| full | l3.p4a.全保留 -> 输出 4 条音频 (数量) | PASS | ok=True streams=4 cmd=…0:a:0 -map 0:a:1 -map 0:a:2 -map 0:a:3 -c:a copy F:\1KeyTranscoder\work\autotest\in\p4a_retention |
| full | l3.p4a.全保留 -> codec 原样 (stream copy, 未重编码) | PASS | [('pcm_s16le', 1), ('pcm_s16le', 1), ('pcm_s16le', 1), ('pcm_s16le', 1)] |
| full | l3.p4a.全保留 -> 视频轨仍在且未重编码 (h264) | PASS | video present |
| full | l3.p4a.全保留 -> 4 条音轨都有内容 (逐轨解码非静音) | PASS | [True, True, True, True] |
| full | l3.p4a.删除 camera:s3 -> 输出 3 条音频 | PASS | ok=True streams=3 cmd=…copy -map 0:a:0 -map 0:a:1 -map 0:a:3 -c:a copy F:\1KeyTranscoder\work\autotest\in\p4a_retention\ |
| full | l3.p4a.删除后 codec/声道形态不变 (仍是原始 PCM) | PASS | [('pcm_s16le', 1), ('pcm_s16le', 1), ('pcm_s16le', 1)] |
| full | l3.p4a.删除后逐样本与源一致 (顺序 + 内容) | PASS | out0==src0:True out1==src1:True out2==src3:True |
| full | l3.p4a.reorder [2,0,3,1] -> 输出 4 条音频且仍可 copy | PASS | ok=True streams=4 cmd=…0:a:2 -map 0:a:0 -map 0:a:3 -map 0:a:1 -c:a copy F:\1KeyTranscoder\work\autotest\in\p4a_retention |
| full | l3.p4a.reorder 逐样本落到正确的输出音轨 (身份未错位) | PASS | out0==src2:True out1==src0:True out2==src3:True out3==src1:True |
| full | l3.p4a.reorder 与源顺序不同 (确实换了位) | PASS |  |
| full | l3.p4a.多声道素材 = 1 条 4CH 流 | PASS | [(1, 4)] |
| full | l3.p4a.4CH 整流保留 -> STREAM_COPY | PASS | ['-map', '0:a:0', '-c:a', 'copy'] |
| full | l3.p4a.4CH 取单声道 -> 拒绝 stream copy (不能假装整流) | PASS | {'path': 'pcm_route', 'streams': 0, 'copyable': False, 'no_audio': False, 'default': False, 'reasons': ['audio_retention |
| full | l3.p4a.拒绝时路径为 PCM_ROUTE (交回 PCM 图, 不是计划非法) | PASS | {'path': 'pcm_route', 'ok': True, 'channels': 1, 'streams': 1, 'reasons': []} |
| full | l3.p4a.4CH 的部分声道由既有 PCM 图承担 (职责不重叠) | PASS |  |
| full | l3.p4a.显式图判定与 run_audio_render 逐例一致 (路由 vs 混音) | PASS | copy-4mono:stream_copy(mix=False,route=True,ok=True) pcm-4ch-subset:pcm_route(mix=False,route=True,ok=True) pcm-mix:pcm_ |
| full | l3.p4a.混音意图自动判定 == 显式 MixBus (优先级未变) | PASS | auto=MixBus plan_buses=1 |
| full | l3.p4a.混音输出身份 = mixN (与源声道身份不同源, 不可 -map) | PASS | ['mix0'] |
| full | l3.p4a.音频决定不依赖视频策略 (视频重编码时音轨集合不变) | PASS | streams=3 expected=3 |
| full | l3.p4a.同一规格的音频 argv 与视频处理无关 (逐字一致) | PASS | ['-map', '0:a:0', '-map', '0:a:1', '-map', '0:a:3', '-c:a', 'copy'] |
| full | l3.p4a.默认规格不改变 -map 0 + -c:a copy (4 条音轨全保留) | PASS | streams=4 args=[] |
| full | l3.p4a.真实 A7M5 素材存在 | FAIL | testsets 素材不存在 |
| full | l3.p4b.素材 = 1 video + 4 audio, 容器 index 与音频序号错开 | PASS | [(1, 'pcm_s16le'), (2, 'pcm_s16le'), (3, 'pcm_s16le'), (4, 'pcm_s16le')] |
| full | l3.p4b.四条执行路径判定正确 (resolve 仍是唯一权威) | PASS | {'none': 'none', 'stream_copy': 'stream_copy', 'pcm_route': 'pcm_route', 'pcm_mix': 'pcm_mix'} |
| full | l3.p4b.route 计划 (4CH 取 2 个声道) -> PCM_ROUTE | PASS | {'path': 'pcm_route', 'ok': True, 'channels': 2, 'streams': 1, 'reasons': []} |
| full | l3.p4b.route PCM 编码成功且 timeline 来自渲染 (不是重新算的) | PASS | {'ok': True, 'codec': 'pcm_s16le', 'reasons': []} |
| full | l3.p4b.route 编码产物事实 = 48000Hz / 2ch / 无损帧数精确 | PASS | {'codec': 'pcm_s16le', 'rate': 48000, 'channels': 2, 'frames': 48000, 'delta': 0} |
| full | l3.p4b.route encode->decode 逐样本一致 (无损回归) | PASS | got=(48000, 2) ref=(48000, 2) |
| full | l3.p4b.route 被选中的 2 个输出声道都有内容 (身份未丢) | PASS | active=[0, 1] |
| full | l3.p4b.mix 计划 -> PCM_MIX (混音仍走 PCM 图) | PASS | {'path': 'pcm_mix', 'ok': True, 'channels': 2, 'streams': 1, 'reasons': []} |
| full | l3.p4b.mix 混音 -> 编码成功且输出身份 = mixN (不是源声道) | PASS | {'ok': True, 'codec': 'pcm_s16le', 'reasons': []} |
| full | l3.p4b.mix 编码产物保留 mixer 的 gain 规则 (未二次缩放) | PASS | peak=0.0924 |
| full | l3.p4b.mix encode->decode 逐样本一致 (混音结果未被编码器改写) | PASS | (48000, 1) vs (48000, 1) |
| full | l3.p4b.aac PCM_ROUTE -> AAC 编码成功 | PASS | {'ok': True, 'codec': 'aac', 'reasons': []} |
| full | l3.p4b.aac 期望帧数来自 timeline, 实测帧数单独记录 | PASS | expected=48000 probed=48000 delta=0 |
| full | l3.p4b.aac 编码时长与 timeline 一致 (允许帧对齐) | PASS | 1.0000 vs 1.0000 |
| full | l3.p4b.aac decode 回来的样本数合理 (真正解码验证) | PASS | decoded=48128 |
| full | l3.p4b.copy 整流计划仍走 -map + -c:a copy (未强制重编码) | PASS | ['-map', '0:a:0', '-map', '0:a:1', '-map', '0:a:2', '-map', '0:a:3', '-c:a', 'copy'] |
| full | l3.p4b.编排 (a) video copy + audio copy -> MP4 | PASS | {'ok': True, 'audio_streams': 1, 'reasons': []} |
| full | l3.p4b.编排 (b) video copy + PCM_ROUTE + encoded audio | PASS | {'ok': True, 'audio_streams': 1, 'reasons': []} |
| full | l3.p4b.编排 (c) video copy + PCM_MIX + encoded audio | PASS | {'ok': True, 'audio_streams': 1, 'reasons': []} |
| full | l3.p4b.编排 (d) 两条音频 -> 两条音轨且顺序 = 传入顺序 | PASS | {'ok': True, 'audio_streams': 2, 'reasons': []} |
| full | l3.p4b.sync 4CH 各延迟 -> estimate + apply 成功 | PASS | offsets={'cam:s0:c0': 0, 'cam:s0:c1': 60, 'cam:s0:c2': -47, 'cam:s0:c3': 83} written=3 |
| full | l3.p4b.sync 矫正后的 plan 经编码成功 (offset 由 timeline 承担) | PASS | {'ok': True, 'codec': 'pcm_s16le', 'reasons': []} |
| full | l3.p4b.sync 编码产物里 4 个声道落到同一 timeline 位置 | PASS | starts=[9683, 9683, 9683, 9683] expected_all_equal |
| full | l3.p4b.sync 编码产物声道内容逐样本一致 (真的对齐了) | PASS | shape=(48130, 4) |
| full | l3.p4b.sync 对齐落点 = base + max(delay) (沿用既有语义) | PASS | start=9683 expected=9683 |
| full | l3.p4b.sync 编码无损 -> 帧数与 timeline 完全一致 | PASS | 48130 vs 48130 |
| full | l3.p4b.sync offset 来自 timeline, 编码器没有重算 sync | PASS |  |
| full | l3.p4b.sync 同步音频进入最终容器且时长 = timeline | PASS | container=1.0027 timeline=1.0027 |
| full | l3.p4b.sync 同步路径下视频 hash 依然不变 | PASS | hash compared |
| full | l3.p4b.video 视频 basic stream hash 在四种音频处理下完全一致 | PASS | src=256442df2327cbbf {'copy': '256442df2327cbbf', 'route': '256442df2327cbbf', 'mix': '256442df2327cbbf', 'multi': '2564 |
| full | l3.p4b.video 视频 codec/宽/高/帧率 与视频产物一致 | PASS | [True, True, True, True] |
| full | l3.p4b.video composer 只 stream copy 视频 (无视频编码参数) | PASS | ['1:a:0', '-c:a', 'copy', '-map_metadata', '0', '-map_chapters', '-1', 'F:\\1KeyTranscoder\\work\\autotest\\in\\p4b_enco |
| full | l3.p4b.video composer 的音频参数只有 -map / -c:a copy | PASS | ['F:\\1KeyTranscoder\\tools\\ffmpeg.exe', '-v', 'error', '-nostdin', '-y', '-i', 'F:\\1KeyTranscoder\\work\\autotest\\in |
| full | l3.p4b.编排 输出的音轨 codec/声道/采样率 = 编码产物 | PASS | [('pcm_s16le', 2, '48000')] |
| full | l3.p4b.编排 音轨在容器里的顺序 = 传入顺序 (身份未错位) | PASS | freqs=[440, 550] |
| full | l3.p4b.duration 容器里的音频时长 = timeline 时长 | PASS | container=1.0000 timeline=1.0000 |
| full | l3.p4b.duration 音频长于视频时不被截断 (-shortest 未启用) | PASS | audio=3.0000 timeline=3.0000 shortest=False |
| full | l3.p4b.duration 音频长于视频时容器时长取二者较长 | PASS | container=3.0000 audio=3.0000 |
| full | l3.p4b.video 音频更长时视频 hash 依然不变 | PASS | hash compared |
| full | l3.p4b.lifecycle 中间渲染 WAV 默认被清理 (无工作区垃圾) | PASS | leftovers=[] |
| full | l3.p4b.lifecycle keep_intermediate=True 时保留中间产物 | PASS | kept=['lifecycle_keep.render.wav'] |
| full | l3.p4b.lifecycle 失败路径同样清理中间产物 | PASS | ok=False leftovers=[] |
| full | l3.p4c.素材 = 1 video + 4 audio | PASS | [(1, 'pcm_s16le'), (2, 'pcm_s16le'), (3, 'pcm_s16le'), (4, 'pcm_s16le')] |
| full | l3.p4c.生产探测给出稳定声道身份 (计划文件可写) | PASS | ['source:s1:c0', 'source:s2:c0', 'source:s3:c0', 'source:s4:c0'] |
| full | l3.p4c.T1 默认路径 (无 --audio-plan) 生产入口成功 | PASS | rc=0 out=clip.MP4 file_ok=True |
| full | l3.p4c.T1 默认路径保留全部 4 条音轨 (既有行为) | PASS | 4 tracks |
| full | l3.p4c.T1 默认路径视频 hash 可基准化 | PASS | c7828f3cd46d8ff6 |
| full | l3.p4c.T2 整流保留 (选 2 条 / 重排) 生产入口成功 | PASS | rc=0 tracks=2 file_ok=True |
| full | l3.p4c.T2 保留的音轨仍可解码出内容 (不是空轨) | PASS | 2 decoded |
| full | l3.p4c.T3 多声道素材 (1×4CH) 探测出 4 个声道身份 | PASS | ['source:s1:c0', 'source:s1:c1', 'source:s1:c2', 'source:s1:c3'] |
| full | l3.p4c.T3 PCM_ROUTE (4CH 取 2 声道) 生产入口成功 | PASS | rc=0 channels=2 |
| full | l3.p4c.T3 路由后的音轨逐样本可解码 (帧数 = timeline) | PASS | frames=48000 |
| full | l3.p4c.T3 整流选择 + PCM 编码计划 生产入口成功 | PASS | rc=1 tracks=2 |
| full | l3.p4c.T4 PCM_MIX 经生产编排层成功 (身份 = mixN) | PASS | path=pcm_mix {'ok': True, 'applied': True, 'path': 'pcm_mix', 'audio_streams': 1, 'alignment': 'alignment_default_pcm',  |
| full | l3.p4c.T4 混音产物保留 gain 规则且可解码 | PASS | frames=48000 peak=0.0924 |
| full | l3.p4c.T5 sync 结果经生产编排层写入音频输出 | PASS | est_ok=True applied=0 path=stream_copy {'ok': True, 'applied': True, 'path': 'stream_copy', 'audio_streams': 4, 'alignme |
| full | l3.p4c.T5 同步后的音轨逐条可解码 (同步信息没在编排中丢失) | PASS | tracks=4 |
| full | l3.p4c.T6 4CH 素材的独立视频基准可得 | PASS | ad80812892925bb9 |
| full | l3.p4c.T6 同素材下视频基本流 sha256 与默认路径完全一致 | PASS | base=c7828f3cd46d8ff6 {'default': 'c7828f3cd46d8ff6', 'keep': 'c7828f3cd46d8ff6', 'mix': 'c7828f3cd46d8ff6', 'sync': 'c7 |
| full | l3.p4c.T6 4CH 素材加音频计划后视频 hash 与其基准一致 | PASS | base=ad80812892925bb9 route=ad80812892925bb9 |
| full | l3.p4c.T6 视频 codec/宽/高/帧率与默认路径一致 | PASS | properties compared |
| full | l3.p4c.T7 选择不存在的声道 -> 生产入口明确失败 (不静默忽略) | PASS | rc=1 file_ok=False produced=none |
| full | l3.p4c.T7 计划文件含未知键 -> 明确失败 | PASS | rc=2 |
| full | l3.p4c.T8 空选择计划 -> 与默认路径一致 (4 轨, 未重编码) | PASS | rc=0 tracks=4 file_ok=True |
| full | l3.p4c.T8 空选择计划下视频 hash 仍等于默认路径 | PASS | hash compared |
| full | l3.p4c.T9 硬件后端接受 --audio-plan (不再启动即拒绝) | PASS | rc=1 tracks=2 |
| full | l3.p4c.T9 硬件后端上计划不适用该文件时逐文件明确失败 (不静默忽略) | PASS | rc=1 |
| full | l3.p4c.T9 --audio-plan + --channel-sync -> 计划让位 (A3, rc=0) | PASS | rc=0 |
| full | l3.p4c.T9 --remux + --audio-plan -> 硬拒绝 (rc=2, 不产出) | PASS | rc=2 tail=[FATAL] --remux cannot be combined with --audio-plan. |
| full | p5.fmt 素材 = 1 video + 4 audio (PCM) | PASS | ['pcm_s16le', 'pcm_s16le', 'pcm_s16le', 'pcm_s16le'] |
| full | p5.fmt 视频专用产物 (Composer 的输入 0) | PASS |  |
| full | p5.fmt 视频基准 hash 可得 | PASS | 0412b6ccdba2d2aa |
| full | p5.fmt.T1 PCM + auto: alignment 默认 ENABLED 且不猜 reference | PASS | alignment_default_pcm applied=0 |
| full | p5.fmt.T1 无 reference 时不会为了 alignment 重新编码 (仍整流保留) | PASS | path=stream_copy encoded=0 tracks=2 |
| full | p5.fmt.T1 PCM -> PCM 默认输出 (§6) | PASS | {'codec': 'pcm', 'bitrate': '', 'codec_origin': 'source', 'bitrate_origin': 'none', 'reasons': []} |
| full | p5.fmt.T1 视频基本流 sha256 未变 | PASS | 0412b6ccdba2d2aa |
| full | p5.fmt compressed 素材探测出 aac + 可判定 bitrate | PASS | aac 152201 |
| full | p5.fmt.T2 compressed + auto: 默认不 alignment, 不警告 | PASS | alignment_default_compressed [] |
| full | p5.fmt.T2 compressed 默认 NO decode / NO re-encode (原流保留) | PASS | path=stream_copy ['aac'] |
| full | p5.fmt.T2 compressed 默认保持 source codec + source bitrate | PASS | {'codec': 'aac', 'bitrate': '152201', 'codec_origin': 'source', 'bitrate_origin': 'source', 'reasons': []} |
| full | p5.fmt.T2 视频基本流 sha256 未变 | PASS | 0412b6ccdba2d2aa |
| full | p5.fmt.T3 可测素材 (共享内容 + 480 样本延迟 + Opus/AAC 转码) 生成 | PASS | opus=True aac=True |
| full | p5.fmt.T3 参与的 AAC + enabled -> 显式拒绝 (A3: 不再 warning+重编码) | PASS | {'ok': False, 'applied': False, 'path': 'none', 'audio_streams': 0, 'alignment': 'alignment_enabled_rejected_non_pcm', ' |
| full | p5.fmt.T3 拒绝发生在解码前: 无 offset / 无编码 / 无产物 | PASS | applied=0 encoded=0 groups=0 exists=False |
| full | p5.fmt.T3 错误条目点名非 PCM 流 (AAC) + 稳定错误码 | PASS | [{'reason': 'alignment_enabled_rejected_non_pcm', 'detail': 'AUDIO PLAN REJECTED: alignment=enabled is PCM-only (partici |
| full | p5.fmt.T4 参与的 Opus + enabled -> 显式拒绝 (与 AAC 同一规则) | PASS | {'ok': False, 'applied': False, 'path': 'none', 'audio_streams': 0, 'alignment': 'alignment_enabled_rejected_non_pcm', ' |
| full | p5.fmt.T4b 未参与的压缩流不否决 enabled (participating-only §4.9) | PASS | {'ok': True, 'applied': True, 'path': 'stream_copy', 'audio_streams': 2, 'alignment': 'alignment_enabled_pcm', 'codec':  |
| full | p5.fmt.T4b 未参与压缩流仍在计划里但未进产物 (证明是 participating 判定) | PASS | plan_sources=['source', 'clip_tgt.aac'] out=['pcm_s16le', 'pcm_s16le'] |
| full | p5.fmt.T4b 视频基本流 sha256 未变 (参与对齐不动视频) | PASS | 0412b6ccdba2d2aa |
| full | p5.fmt.T5 外挂 PCM -> 独立流 -> Opus 64k (manual override) 成功 | PASS | {'ok': True, 'applied': True, 'path': 'pcm_route', 'audio_streams': 2, 'alignment': 'alignment_default_pcm', 'codec': 'o |
| full | p5.fmt.T5 手动 bitrate 记录为 manual 且逐组生效 | PASS | [{'codec': 'opus', 'bitrate': '64k', 'codec_origin': 'manual', 'bitrate_origin': 'manual', 'reasons': []}, {'codec': 'op |
| full | p5.fmt.T5 手动 bitrate 真的到达编码器 (256k 产物 > 64k 产物) | PASS | 64k=12770B 256k=34366B |
| full | p5.fmt.T5 视频基本流 sha256 未变 | PASS | 0412b6ccdba2d2aa |
| full | p5.fmt.T6 PCM + bitrate -> 生产编排明确失败且不产出半成品 | PASS | ['audio_format_bitrate_not_applicable'] exists=False |
| full | p5.fmt.T6 只给 bitrate (codec 继承为 PCM) -> 同样明确拒绝 | PASS | ['audio_format_bitrate_not_applicable'] exists=False |
| full | p5.fmt.T7 真实 1kt.py: 无 encode 块时按输入格式继承 (AAC 保持) | PASS | rc=0 ['aac'] |
| full | p5.fmt.T8 真实 1kt.py: enabled + 参与 AAC -> 非零退出 + 稳定错误码 | PASS | rc=1 |
| full | p5.fmt.T8 显式拒绝不产出半成品 (CLI 输出目录为空) | PASS | [] |
| full | p5.ext 真实外挂素材 (WAV/AAC/Opus + 不匹配文件) 生成 | PASS |  |
| full | p5.ext 真实文件被发现并按确定性顺序纳入 | PASS | ['clip.wav', 'clip_01.aac', 'clip-02.opus', 'clip_notes.wav'] ['clip.wav', 'clip_01.aac', 'clip-02.opus', 'clip_notes.wa |
| full | p5.ext 不匹配的文件 (other.wav) 未被纳入 | PASS |  |
| full | p5.ext 每个外挂文件都进入既有 AudioSource 体系 (§16/§28) | PASS | {'clip.wav': <AudioInputFormat.PCM: 'pcm'>, 'clip_01.aac': <AudioInputFormat.COMPRESSED: 'compressed'>, 'clip-02.opus':  |
| full | p5.ext.T1 真实 1kt.py: external 块把同目录外挂音频并进输出 | PASS | rc=0 tracks=6 |
| full | p5.ext.T1 顺序 = 原视频音频在前, 外挂按发现顺序在后 (§22/§29) | PASS | [('pcm_s16le', 1), ('pcm_s16le', 1), ('pcm_s16le', 1), ('aac', 2), ('opus', 1), ('pcm_s16le', 1)] |
| full | p5.ext.T1 外挂 compressed 流原样保留 (codec 未被改写) | PASS | ['pcm_s16le', 'pcm_s16le', 'pcm_s16le', 'aac', 'opus', 'pcm_s16le'] |
| full | p5.ext.T2 4CH 外挂 + independent mapping -> 4 × mono (§26) | PASS | {'ok': True, 'applied': True, 'path': 'pcm_route', 'audio_streams': 4, 'alignment': 'alignment_default_pcm', 'codec': 'p |
| full | p5.ext.T2 4CH 外挂 + 2CH grouped -> 2 × stereo (§25) | PASS | {'ok': True, 'applied': True, 'path': 'pcm_route', 'audio_streams': 2, 'alignment': 'alignment_default_pcm', 'codec': 'p |
| full | p5.ext.T2 6CH 外挂 + 2CH grouped -> 3 × stereo | PASS | {'ok': True, 'applied': True, 'path': 'pcm_route', 'audio_streams': 3, 'alignment': 'alignment_default_pcm', 'codec': 'p |
| full | p5.ext.T2 8CH 外挂 + 2CH grouped -> 4 × stereo (不塌成 1×8CH) | PASS | {'ok': True, 'applied': True, 'path': 'pcm_route', 'audio_streams': 4, 'alignment': 'alignment_default_pcm', 'codec': 'p |
| full | p5.ext.T3 3CH 外挂 + 2CH grouped -> 2CH + 1CH (奇数剩余保留) | PASS | {'ok': True, 'applied': True, 'path': 'pcm_route', 'audio_streams': 2, 'alignment': 'alignment_default_pcm', 'codec': 'p |
| full | p5.ext.T3 3CH 外挂 + independent -> 3 × mono | PASS | {'ok': True, 'applied': True, 'path': 'pcm_route', 'audio_streams': 3, 'alignment': 'alignment_default_pcm', 'codec': 'p |
| full | p5.ext.T4 输出总声道数 == 输入总声道数 (一个都没丢) (§38) | PASS | {4: 4, 6: 6, 8: 8, 3: 3} |
| full | p5.ext.T5 外挂 PCM WAV 作为 alignment 目标: 估计出 480 样本 | PASS | {'clip_tgt.wav:s0:c0': 480.0} {'ok': True, 'applied': True, 'path': 'pcm_route', 'audio_streams': 2, 'alignment': 'align |
| full | p5.ext.T5 对齐后两路 PCM 内容重合 (lag = 0 ±2) | PASS | lag=0 |
| full | p5.ext.T5 外挂 PCM 对齐后仍是 PCM 输出 + 视频 hash 不变 | PASS | ['pcm_s16le', 'pcm_s16le'] |
| full | p5.ext.T5 外挂来源可与原视频声道一起被显式选择 (§39) | PASS | ['clip_x.wav'] ['source:s1:c0', 'clip_x.wav:s0:c0'] |
| full | p5.ext.T6 加入外挂音频后视频基本流 sha256 不变 | PASS | base=256442df2327cbbf ext=256442df2327cbbf |
| full | v08hw 素材 = 1 video + 1×4CH audio (强制 PCM 路径的形态) | PASS | [('pcm_s16le', 4)] |
| full | v08hw 外挂对齐素材 (PCM ref + 晚到 480 样本的 Opus) 生成 | PASS |  |
| full | v08hw 硬件解码素材是白名单组合 (hevc/4:2:0/10bit) | PASS | yuv420p10le |
| full | v08hw.nvenc 默认路径 (无计划) 真实硬件编码成功 | PASS | rc=0 clip.MP4 |
| full | v08hw.qsv 默认路径 (无计划) 真实硬件编码成功 | PASS | rc=0 clip.MP4 |
| full | v08hw.nvenc+PCM 4CH 取 2 声道 -> 单条 2ch PCM 输出 | PASS | rc=0 [('pcm_s16le', 2, '48000')] |
| full | v08hw.nvenc+PCM 视频基本流 sha256 与默认路径一致 | PASS | e09fe9d62eb8c9d1 vs e09fe9d62eb8c9d1 |
| full | v08hw.nvenc+Opus 手动 96k -> 单条 opus 2ch | PASS | rc=0 [('opus', 2, '48000')] |
| full | v08hw.nvenc+AAC 手动 128k -> 单条 aac 2ch | PASS | rc=0 [('aac', 2, '48000')] |
| full | v08hw.nvenc+AAC 视频基本流 sha256 与默认路径一致 | PASS | e09fe9d62eb8c9d1 |
| full | v08hw.nvenc+外挂 WAV -> 2 条音轨, 顺序 = 发现顺序 (§25) | PASS | rc=0 [('pcm_s16le', 1, '48000'), ('pcm_s16le', 1, '48000')] hz=[300.0, 700.0] |
| full | v08hw.nvenc+compressed 显式 alignment -> 显式拒绝 (非零退出) | PASS | rc=1 reason=True |
| full | v08hw.nvenc+拒绝点名非 PCM 流 (Opus) + 解码前拒绝 + 无半成品 | PASS | rejected=[] |
| full | v08hw.nvenc 硬件编码 + 计划: 编码成功 | PASS | rc=0/0 |
| full | v08hw.nvenc 计划不改变硬件解码下的视频基本流 | PASS | 8ad8ea31ad8463c5 vs 8ad8ea31ad8463c5 |
| full | v08hw.nvenc 硬件解码 + 计划: 音频按计划保留 1 条 | PASS | [('pcm_s16le', 1, '48000')] |
| full | v08hw.qsv+PCM 4CH 取 2 声道 -> 单条 2ch PCM 输出 | PASS | rc=0 [('pcm_s16le', 2, '48000')] |
| full | v08hw.qsv+PCM 视频基本流 sha256 与默认路径一致 | PASS | 54b1c6d139ab2013 vs 54b1c6d139ab2013 |
| full | v08hw.qsv+Opus 手动 96k -> 单条 opus 2ch | PASS | rc=0 [('opus', 2, '48000')] |
| full | v08hw.qsv+AAC 手动 128k -> 单条 aac 2ch | PASS | rc=0 [('aac', 2, '48000')] |
| full | v08hw.qsv+AAC 视频基本流 sha256 与默认路径一致 | PASS | 54b1c6d139ab2013 |
| full | v08hw.qsv+外挂 WAV -> 2 条音轨, 顺序 = 发现顺序 (§25) | PASS | rc=0 [('pcm_s16le', 1, '48000'), ('pcm_s16le', 1, '48000')] hz=[300.0, 700.0] |
| full | v08hw.qsv+compressed 显式 alignment -> 显式拒绝 (非零退出) | PASS | rc=1 reason=True |
| full | v08hw.qsv+拒绝点名非 PCM 流 (Opus) + 解码前拒绝 + 无半成品 | PASS | rejected=[] |
| full | v08hw.qsv 硬件编码 + 计划: 编码成功 | PASS | rc=0/0 |
| full | v08hw.qsv 计划不改变硬件解码下的视频基本流 | PASS | 627f9c9e00e4c4fa vs 627f9c9e00e4c4fa |
| full | v08hw.qsv 硬件解码 + 计划: 音频按计划保留 1 条 | PASS | [('pcm_s16le', 1, '48000')] |
| full | v08hw 空计划 -> 与默认路径完全一致 (音轨/视频 hash 都没变) | PASS | rc=0 [('pcm_s16le', 4, '48000')] |
| full | v08hw 空计划不触发视频专用命令派生 (日志里没有 AUDIO 步骤) | PASS | no audio step in log |
| full | v08hw.parity 同一个 AudioPlan: x265/svtav1/nvenc/qsv 音频结构完全一致 | PASS | {'x265': (('aac', 2, '48000'),), 'svtav1': (('aac', 2, '48000'),), 'nvenc': (('aac', 2, '48000'),), 'qsv': (('aac', 2, ' |
| full | v08hw.av1 QSV AV1 + 计划 -> 真实编码成功 (av1 + 计划音频) | PASS | rc=0 av1 [('pcm_s16le', 1, '48000')] |
| full | v08hw.av1 NVENC AV1 有/无计划均真实编码成功 | PASS | planned/default: rc=0/0 produced=True/True plan_tail=F:\1KeyTranscoder\work\autotest\in\p5hw\av1_nvenc\logs\dashboard.js |
| full | v08hw.sony 真实 Sony 素材可用 | FAIL | missing F:\1KeyTranscoder\testsets\a7m4_4k30p_264_hi422p_xavcs\C9037.MP4 |
| full | v08hw.cli --audio-plan + --channel-sync -> 计划让位 (rc=0, INFO) | PASS | ["[INFO] --audio-plan present: automatic channel-sync auto-enable yields to the plan's alignment decision", '2026-11-28  |
| full | v08hw.cli 硬件后端上非法计划 -> 明确失败, 不产出半成品 | PASS | rc=1 |
| full | dji-l3: 从真实分段裁出 2 s 测试片 | PASS | ['DJI_20261115164247_0025_D.MP4', 'DJI_20261115170843_0026_D.MP4'] |
| full | dji-l3: 裁片仍带 djmd/dbgi/tmcd 数据轨 | PASS | [('dbgi', 'djmd', 'tmcd'), ('dbgi', 'djmd', 'tmcd')] |
| full | dji-l3: 真实裁片无损连接成功 (ok=True, 无错误) | PASS | errors=[] |
| full | dji-l3: 连接后长度 = 各段之和 (误差 < 0.5 s) | PASS | 4.005s vs 4.004s |
| full | dji-l3: 连接后三种数据轨完整 | PASS | ['dbgi', 'djmd', 'tmcd'] |
| full | dji-l3: 连接后视频为 CFR 30000/1001, time_base=1/30000 | PASS | 30000/1001 / 1/30000 |
| full | dji-l3: 连接后帧数 = 各段帧数之和 (无边界丢帧/补帧) | PASS | got=120 want=120 |
| full | dji-l3: staging 树生成 1 个连接文件 + 1 个硬链接源 | PASS | sources=['DJI_20261115153941_0024_D.MP4', 'DJI_20261115164247_0025_D__joined.MP4'] |
| full | dji-l3: staging 输入数 = 连接组数 + 独立文件数 | PASS | ['DJI_20261115153941_0024_D.MP4', 'DJI_20261115164247_0025_D__joined.MP4'] |
| full | dji-l3: staging 树清理后不存在 | PASS |  |
| full | dji-l3: 普通容器重封装保留 djmd/dbgi/tmcd | PASS | ['dbgi', 'djmd', 'hvc1', 'mp4a', 'tmcd'] |
| full | dji-l3: --no-metadata 重封装后只剩视频+音频 (无 tmcd) | PASS | ['soun', 'vide'] |
| full | dji-l3: place_final(drop_data_tracks) 同后缀也重封装剥轨 | PASS | handlers=['soun', 'vide'] intermediate_gone=True |
| full | v0924.help --help 退出码 0 | PASS | rc=0 len=2797 |
| full | v0924.help --help 含全部常用选项 | PASS | missing=[] |
| full | v0924.help --help 含示例 (Examples / 可复制命令行) | PASS | examples=True |
| full | v0924.help --help 全英文 (无 CJK) | PASS | cjk='' |
| full | v0924.help --help-all 退出码 0 | PASS | rc=0 len=11873 |
| full | v0924.help --help-all 含 parser 注册的每一个长选项 | PASS | expected=60 missing=[] |
| full | v0924.help --help-all 含示例与分组参考 | PASS | examples=True usage=True |
| full | v0924.help --help-all 全英文 (无 CJK) | PASS | cjk='' |
| full | v0924.help 两个视图是两个不同的输出 | PASS | short=2797 full=11873 |
| full | v0924.dashboard 状态 JSON 已写出 | PASS | C:\Users\吴汶睿\AppData\Local\Temp\1kt-v0924-7p0yy0xb\dash\dashboard.json |
| full | v0924.dashboard JSON 行字段 frames/total_frames/fps 落盘 | PASS | frames=12345 total=23456 fps=45.6 |
| full | v0924.dashboard finished 标记落盘 | PASS | finished=True |
| full | v0924.dashboard 看板窗口含进行中文件行 | PASS | enc01=True enc02=True |
| full | v0924.dashboard 看板显示帧进度 (12,345 / 23,456 frames) | PASS | progress=True |
| full | v0924.dashboard 看板显示速度 (45.6 fps) | PASS | fps=True |
| full | v0924.dashboard 看板自动跟随进行中文件 (滚动标记) | PASS | marker=True |
| full | v0924.dashboard 看板窗口到达队尾 (queued 行可见) | PASS | tail=True |
| full | v0924.cancel request_stop 终止已注册子进程 | PASS | rc=1 signalled=1 |
| full | v0924.cancel request_stop 后 is_stopped() 为真 | PASS | stopped=True |
| full | v0924.cancel request_stop 返回被登记的进程数 | PASS | signalled=1 |
| full | v0924.cancel 线程池: Ctrl+C 立即传播 (不等待 worker) | PASS | propagated=True elapsed=0.000s |
| full | v0924.cancel 线程池: KeyboardInterrupt 路径已 shut down | PASS | _shutdown=True |
| full | v0924.cancel 线程池: 中断设置全局停止标志 | PASS | stopped=True |
| full | v0924.cancel reset() 清空停止标志 | PASS | stopped=False |
| full | v0924.decode Sony + 保留元数据 -> 软件解码 (预防性, 非回退) | PASS | hw=False reader=avsw reason=sony_hardware_decode_safety warnings=[] |
| full | v0924.decode Sony 软件决策不是失败/回退警告 | PASS | warnings=[] |
| full | v0924.decode Sony + --no-metadata -> 硬件解码 (元数据轨已丢) | PASS | hw=True reader=avhw reason=sony_no_metadata_hardware_attempt |
| full | v0924.decode 非 Sony -> 硬件解码 | PASS | hw=True reader=avhw reason=native_hw_integrity_ok |
| full | v0924.decode policy=off -> 软件解码 | PASS | hw=False reader=avsw reason=policy_off |
| full | v0924.hwconv 需要转换时给出候选路由 | PASS | candidates=[['scale_cuda=format=nv12', 'hwdownload,format=nv12', 'format=yuv420p']] |
| full | v0924.hwconv 首选 = 设备端 scale_cuda -> hwdownload -> CPU format | PASS | filters=['scale_cuda=format=nv12', 'hwdownload,format=nv12', 'format=yuv420p'] |
| full | v0924.hwconv 无纯 CPU 下载候选 (转换不落到 swscale) | PASS | pure_download_candidates=[] |
| full | v0924.hwconv 无 caps -> 软件计划 (no_ffmpeg_caps) | PASS | substrate=sw reason=no_ffmpeg_caps |
| full | v0924.hwconv KTS_FFMPEG_HWDECODE=off -> 软件计划 (forced_off) | PASS | substrate=sw reason=forced_off |
| full | v0924.ct 生成两个仅 creation_time 不同的 0.2s 素材 | PASS | rc=0/0 |
| full | v0924.ct 前置条件: 两素材 moov 时间不同 | PASS | src={'mvhd': (3705321600, 3705321600), 'tracks': [(1, 3705321600, 3705321600, 3705321600, 3705321600)]} out={'mvhd': (37 |
| full | v0924.ct 首次调用返回被补丁的时间字段数 (mvhd+tkhd+mdhd) | PASS | patched=6 |
| full | v0924.ct mvhd creation/modification 已复制源文件 | PASS | src=(3705321600, 3705321600) out=(3705321600, 3705321600) |
| full | v0924.ct 逐轨 tkhd/mdhd 时间已复制源文件 | PASS | src_tracks=[(1, 3705321600, 3705321600, 3705321600, 3705321600)] out_tracks=[(1, 3705321600, 3705321600, 3705321600, 370 |
| full | v0924.ct 第二次调用幂等 (字段数相同, 文件不再变化) | PASS | patched_again=6 stable=True |
| full | v0924.gyro _max_bytes 默认 0 (关闭大小门) | PASS | max_bytes=0 |
| full | v0924.gyro 超过 KTS_GYROFLOW_MAX_BYTES -> SKIPPED/memory_guard | PASS | status=SKIPPED reason=memory_guard |
| full | v0924.gyro 大小门命中时不执行缺失的 Gyroflow (快速返回) | PASS | elapsed=0.000s exports=[] |
| full | v0924.gyro _timeout_sec 默认 3600 | PASS | timeout=3600 |
| full | v0924.gyro KTS_GYROFLOW_TIMEOUT=123 -> 123 | PASS | timeout=123 |
| full | v0924.gyro 非法 KTS_GYROFLOW_TIMEOUT -> 默认 3600 | PASS | timeout=3600 |
| full | v0924.gyro _affinity_mask 默认 None 或正整数 | PASS | mask=16383 |
| full | v0924.gyro _priority_flag 默认 BELOW_NORMAL (0x4000) | PASS | flag=0x4000 |
| full | v0924.gyro KTS_GYROFLOW_PRIORITY=normal -> 0 | PASS | flag=0x0 |
| full | watchfolder: standalone suite | PASS | rc=0 | RESULT: 101 passed, 0 failed, 0 skipped | elapsed 32.0s | ======================================================= |
