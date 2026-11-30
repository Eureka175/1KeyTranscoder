#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Sony 容器层恢复 —— **只走 fast_restore**（v0.9.24 起）。

历史上这里有一条"标准流程"：MP4Box ``-new`` mux -> ``-ref``(reconstruct)
-> ``-flat`` -> ``-brand`` -> uuid 字节插入 -> item_type 补丁。每一步 GPAC
都会整文件重写：50 GiB 素材上实测 ``-ref`` 单步 17 分钟推进不到 1 GiB，
整条链需要 3~5 次全文件写入，长镜头素材上实际不可用。

2026-11-01 起 ``preservation/fast_restore.py`` 提供了字节级恢复：
GPAC 只写一次 stage（``-flat`` + 与源等长的 ftyp），随后一次顺序读写
重建 ``ftyp/root-uuid/mdat/moov/meta``，验证后即为成品。2026-11-25
（v0.9.24）用户决定：**全部容器恢复统一使用 fast_restore，多趟模式弃用**。

本模块因此只保留一层编排：

1. 提取源 bundle（Sony 元数据清单）；
2. 直接让 GPAC 写最终文件（flat），尝试 ``fast_restore_inplace``（只补
   ftyp/moov/uuid/meta，mdat 不动）；
3. in-place 不可用或失败 -> ``fast_restore_from_stage``（一次顺序拷贝）；
4. 结构校验失败/两条路径都失败 -> 抛异常，由调用方把该文件判失败。

**不再回退多趟 GPAC 恢复**：静默降级会把"看起来成功、实际元数据被剥掉"
的文件当成成品交出去，这正是 fast_restore 要根除的缺陷。

依赖倒置：`core/channel_sync.py` 是音频同步层，不 import 本模块；它通过
``restore_metadata`` 钩子把它注入透明重封装（见 `run_channel_sync`）。
``restore_sony_container`` 是新的推荐名，``restore_after_transparent_remux``
保留为兼容别名（archive_repair / 既有测试仍在用）。
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Callable

__all__ = [
    "restore_after_transparent_remux",
    "restore_sony_container",
    "set_fast_restore_mode",
]


def set_fast_restore_mode(mode: bool | None) -> None:
    """兼容垫片（v0.9.24）：fast restore 已是唯一路径，本函数不再改变行为。

    旧测试/诊断脚本用它强制"标准多趟模式"做对照。多趟模式已删除，保留空
    实现只为避免旧调用点 ImportError；新代码不应再调用它。
    """
    del mode


def _fast_brand_args(
    source: Path, bundle: Any
) -> tuple[str | None, tuple[str, ...]]:
    """GPAC ``-brand``/``-ab`` flags whose output ftyp size equals the source.

    in-place 恢复要求 stage ftyp 与源 ftyp **等长**，否则覆盖 ftyp 会移动
    mdat。GPAC 默认输出 ``isom`` + major（若非 isom）；每个 ``-ab`` 附加
    4 字节。对 Sony XAVC 源（32 字节 ftyp：XAVC + mp42 + nras + iso6），
    ``-brand XAVC -ab mp42 -ab nras`` 正好复现 32 字节。
    返回 ``(None, ())`` 表示无法凑出等长 ftyp -> 调用方走 copy 恢复。
    """
    from preservation import isobmf

    src_ftyp = next((b for b in isobmf.root_boxes(source)
                     if b.type == "ftyp"), None)
    major = bundle.major_brand
    if src_ftyp is None or not major:
        return None, ()
    size = int(src_ftyp.size)
    if size < 20 or (size - 16) % 4:
        return None, ()
    n_total = (size - 16) // 4          # number of compat brand entries
    base = 1 + (1 if major != "isom" else 0)
    needed = n_total - base
    compat = [b for b in (bundle.compatible_brands or [])
              if b and b not in (major, "isom")]
    if needed < 0 or needed > len(compat):
        return None, ()
    return major, tuple(compat[:needed])


def _has_sony_container_metadata(source: Path, bundle: Any) -> bool:
    """源是否携带可恢复的 Sony 容器层元数据 (uuid / file meta / trak uuid)。"""
    from preservation import isobmf

    for box in isobmf.root_boxes(source):
        if box.type in ("uuid", "meta"):
            return True
    if getattr(bundle, "boxes", None):
        return True
    return False


def _verify(
    source: Path, target: Path, *, ftyp_from_source: bool,
    log: Callable[[str], None],
) -> dict[str, Any]:
    from preservation.fast_restore import verify_fast_restore_structure

    ver = verify_fast_restore_structure(
        source, target, ftyp_from_source=ftyp_from_source)
    if not ver.get("ok"):
        raise RuntimeError(
            "fast restore structural verification failed: "
            + "; ".join(ver.get("problems") or []))
    log(
        "fast-restore: metadata verified — track ids "
        f"{ver.get('track_ids')}, uuid {ver.get('uuid_count')}, "
        f"tref={ver.get('tref_present')}, meta={ver.get('meta_bytes')} B"
    )
    return ver


def restore_after_transparent_remux(
    source: Path,
    adds: list[str],
    dst: Path,
    work_dir: Path,
    gpac: Any,
    log: Callable[[str], None],
    *,
    bundle: Any | None = None,
    bundle_dir: Path | None = None,
    ftyp_from_source: bool = True,
    brand: str | None = None,
    add_brands: tuple[str, ...] = (),
) -> Path | None:
    """把 ``adds`` 组装的 stage 恢复成带完整 Sony 容器元数据的成品。

    返回写入后的 ``dst``。返回 ``None`` 表示**源本身没有 Sony 容器元数据**
    （例如已被 ``--no-metadata`` 剥过的文件）：调用方应直接用 plain mux
    产出（没有东西可恢复，不是失败，也不是回退多趟）。

    ``ftyp_from_source=False`` 保留 stage 自己的 ftyp（AV1 编码路径：不能把
    源 XAVC brand 写回 AV1 成品）。
    """
    from preservation.sony import SonyPreservationBackend

    source = Path(source)
    dst = Path(dst)
    work_dir = Path(work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    dst.parent.mkdir(parents=True, exist_ok=True)

    if bundle is None:
        bundle_dir = Path(bundle_dir or (work_dir / "metadata"))
        sony = SonyPreservationBackend(gpac, None)
        bundle = sony.extract(source, bundle_dir)
    else:
        bundle_dir = Path(bundle_dir or (work_dir / "metadata"))
    log(
        f"channel-sync: Sony metadata — {len(bundle.tracks)} 元数据轨, "
        f"{len(bundle.boxes)} uuid box, nrtm="
        f"{'yes' if bundle.nrtm else 'no'}, "
        f"brand={bundle.major_brand!r}"
    )

    if not _has_sony_container_metadata(source, bundle):
        log(
            "fast-restore: source carries no Sony container metadata "
            "(uuid/meta) — plain mux, nothing to restore"
        )
        return None

    from preservation.fast_restore import (
        fast_restore_from_stage,
        fast_restore_inplace,
    )

    # brand flags: caller-provided wins (AV1), otherwise source-matched.
    if ftyp_from_source:
        brand, add_brands = _fast_brand_args(source, bundle)

    # ---- 1) in-place: GPAC writes the final file flat, then patch moov.
    if ftyp_from_source and brand is None:
        log("fast-restore: ftyp size cannot be matched in place — "
            "using one-pass copy restore")
    else:
        try:
            if dst.exists():
                dst.unlink()
            gpac.mux_new(
                dst, adds, flat=True,
                brand=brand, add_brands=tuple(add_brands or ()),
            )
            stats = fast_restore_inplace(
                source=source, path=dst, bundle=bundle,
                bundle_dir=bundle_dir, log=log,
                ftyp_from_source=ftyp_from_source,
            )
            _verify(source, dst, ftyp_from_source=ftyp_from_source, log=log)
            log(
                "channel-sync: fast restore in-place — bytes rewritten "
                f"{stats.get('bytes_rewritten')}, mdat untouched "
                f"{stats.get('bytes_untouched_mdat')}"
            )
            return dst
        except Exception as exc:                       # noqa: BLE001
            log(
                f"channel-sync: in-place fast restore failed "
                f"({type(exc).__name__}: {exc}) — trying one-pass copy restore"
            )
            try:
                if dst.exists():
                    dst.unlink()
            except OSError:
                pass

    # ---- 2) one-pass copy restore (no standard multi-pass fallback).
    stage = work_dir / "fast_stage.mp4"
    tmp = dst.with_name(dst.name + ".fasttmp")
    for p in (stage, tmp):
        try:
            if p.exists():
                p.unlink()
        except OSError:
            pass
    try:
        gpac.mux_new(
            stage, adds, brand=brand, add_brands=tuple(add_brands or ()))
        stats = fast_restore_from_stage(
            source=source, stage=stage, bundle=bundle,
            bundle_dir=bundle_dir, dst=tmp, log=log,
            ftyp_from_source=ftyp_from_source,
        )
        _verify(source, tmp, ftyp_from_source=ftyp_from_source, log=log)
        os.replace(tmp, dst)
        log(
            "channel-sync: fast restore copy — bytes written "
            f"{stats.get('bytes_written')}"
        )
        return dst
    except Exception:
        for p in (stage, tmp):
            try:
                if p.exists():
                    p.unlink()
            except OSError:
                pass
        raise
    finally:
        try:
            if stage.exists():
                stage.unlink()
        except OSError:
            pass


#: v0.9.24 起的推荐名（语义完全相同）。
restore_sony_container = restore_after_transparent_remux
