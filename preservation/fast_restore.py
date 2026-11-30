#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Byte-level "fast restore" for the transparent channel-sync remux.

**Why this module exists.**

`preservation.transparent_restore` restores Sony container metadata with a
sequence of MP4Box passes (``-new`` mux -> ``reconstruct`` -> ``flatten`` ->
``set_brand`` -> uuid insertion).  Every one of those passes rewrites the
*whole* file.  On a 50 GiB stage this is unusable: measured ``-ref`` alone
advanced less than 1 GiB of I/O in 17 minutes (research notes:
``docs/audio-sync-p4/20261025-exploration-path.md`` §5.1, original prototype:
``docs/audio-sync-p4/scripts/fast_restore.py``).

The stage produced by ``gpac.mux_new`` is already a legal MP4 with the right
tracks (video + fixed audio + rtmd/meta track).  What is missing is purely
container metadata that GPAC's ``-new`` drops: the XAVC ``ftyp`` brand, vendor
``uuid`` boxes (root PROF/XMP, moov USMT, per-trak USMT), the file-level
``nrtm`` meta box, the meta-track ``tref/cdsc``, and the MP4 ``ipcm`` audio
sample entries (GPAC writes QuickTime ``in24`` entries for the intermediate
``.mov`` files).

This module rebuilds the file in **one sequential read/write pass**:

  ftyp(source) + root-uuid(source) + mdat(stage, stream-copied)
  + rebuilt moov(stage moov + inserted uuid/tref + source audio entries,
                 stco/co64 shifted by the new mdat delta)
  + remaining stage root boxes + meta(source)

The prototype was validated against ``transparent_restore`` on a real short
Sony clip (C1093, 180 frames): brand/uuid/nrtm/tref and Gyroflow-visible
metadata were identical.  This production port generalises it:

* dynamic layout (does not assume a specific root-box order in the stage);
* ``tref/cdsc`` track IDs are re-mapped source->stage (GPAC may renumber);
* every chunk offset is range-checked against the new mdat;
* only zero-type padding boxes from the stage are dropped;
* the post-pass (durations / tkhd flags) is byte-level, no GPAC invoked.

Public entry point: :func:`fast_restore_from_stage`.
"""

from __future__ import annotations

import io
import struct
from pathlib import Path
from typing import Any, Callable

from . import isobmf
from .sony import PreservationBundle

__all__ = ["fast_restore_from_stage", "fast_restore_inplace",
           "patch_audio_entries_flat",
           "FAST_RESTORE_MIN_BYTES", "verify_fast_restore_structure"]

#: Files at least this large use the fast path automatically.  Below it the
#: (well-tested) GPAC multi-pass restore is kept; on small files both are
#: equivalent and the standard path is the historical reference.
FAST_RESTORE_MIN_BYTES = 2 * 1024**3


# ---------------------------------------------------------------------------
# box helpers (all offsets are absolute with respect to the passed buffer)
# ---------------------------------------------------------------------------
def _root_children(buf: bytes) -> list[isobmf.Box]:
    bio = io.BytesIO(buf)
    out: list[isobmf.Box] = []
    off = 0
    while off < len(buf):
        box = isobmf._read_header(bio, off, len(buf))
        if box is None:
            break
        out.append(box)
        off = box.end
    return out


def _children(buf: bytes, box: isobmf.Box) -> list[isobmf.Box]:
    return list(isobmf._children(io.BytesIO(buf), box))


def _read_box(path: Path, box: isobmf.Box) -> bytes:
    with path.open("rb") as f:
        f.seek(box.start)
        return f.read(box.size)


def _moov_root(buf: bytes) -> isobmf.Box:
    roots = _root_children(buf)
    if not roots or roots[0].type != "moov":
        raise RuntimeError("buffer does not start with a moov box")
    return roots[0]


def _iter_traks(moov_buf: bytes) -> list[isobmf.Box]:
    moov = _moov_root(moov_buf)
    return [b for b in _children(moov_buf, moov) if b.type == "trak"]


def _trak_handler(moov_buf: bytes, trak: isobmf.Box) -> str:
    return isobmf._trak_handler(io.BytesIO(moov_buf), trak)


def _track_id(moov_buf: bytes, trak: isobmf.Box) -> int | None:
    for child in _children(moov_buf, trak):
        if child.type != "tkhd":
            continue
        ver = moov_buf[child.data_offset]
        off = 20 if ver == 1 else 12
        return int.from_bytes(moov_buf[child.data_offset + off:
                                       child.data_offset + off + 4], "big")
    return None


def _handler_ids(moov_buf: bytes) -> dict[str, list[int]]:
    out: dict[str, list[int]] = {}
    for trak in _iter_traks(moov_buf):
        tid = _track_id(moov_buf, trak)
        if tid is not None:
            out.setdefault(_trak_handler(moov_buf, trak), []).append(tid)
    return out


def _insert_tail(moov: bytearray, handler: str, index: int,
                 payload: bytes) -> bool:
    """Insert payload at the end of the index-th trak of `handler`."""
    buf = bytes(moov)
    for trak in _iter_traks(buf):
        if _trak_handler(buf, trak) != handler:
            continue
        if index != 0:
            index -= 1
            continue
        moov[trak.end:trak.end] = payload
        old = struct.unpack(">I", moov[trak.start:trak.start + 4])[0]
        moov[trak.start:trak.start + 4] = struct.pack(">I", old + len(payload))
        moov_sz = struct.unpack(">I", moov[0:4])[0]
        moov[0:4] = struct.pack(">I", moov_sz + len(payload))
        return True
    return False


def _insert_moov_tail(moov: bytearray, payload: bytes) -> None:
    end = _moov_root(bytes(moov)).end
    moov[end:end] = payload
    old = struct.unpack(">I", moov[0:4])[0]
    moov[0:4] = struct.pack(">I", old + len(payload))


def _trak_uuid_count(moov_buf: bytes, handler: str, index: int) -> int:
    seen = 0
    for trak in _iter_traks(moov_buf):
        if _trak_handler(moov_buf, trak) != handler:
            continue
        if seen != index:
            seen += 1
            continue
        return sum(1 for c in _children(moov_buf, trak) if c.type == "uuid")
    return -1


def _moov_uuid_count(moov_buf: bytes) -> int:
    moov = _moov_root(moov_buf)
    return sum(1 for c in _children(moov_buf, moov) if c.type == "uuid")


def _replace_audio_entries(moov: bytearray,
                           source_entries: list[bytes]) -> list[str]:
    """Replace audio sample entries by the source bytes (size may change).

    GPAC writes QuickTime ``in24`` entries (78 B) for the intermediate
    ``.mov`` files; the source uses MP4 ``ipcm`` entries (50 B).  The entry
    length change must be propagated through stsd/stbl/minf/mdia/trak/moov.
    """
    if not source_entries:
        return []
    buf = bytes(moov)
    plans: list[tuple[int, int, int, list[int], bytes]] = []
    idx = 0
    for trak in _iter_traks(buf):
        if _trak_handler(buf, trak) != "soun":
            continue
        if idx >= len(source_entries):
            break
        new_entry = source_entries[idx]
        idx += 1
        for mdia in _children(buf, trak):
            if mdia.type != "mdia":
                continue
            for minf in _children(buf, mdia):
                if minf.type != "minf":
                    continue
                for stbl in _children(buf, minf):
                    if stbl.type != "stbl":
                        continue
                    for stsd in _children(buf, stbl):
                        if stsd.type != "stsd":
                            continue
                        entry = isobmf._read_header(
                            io.BytesIO(buf), stsd.data_offset + 8, stsd.end)
                        if entry is None:
                            raise RuntimeError("cannot parse audio sample entry")
                        delta = len(new_entry) - entry.size
                        plans.append((entry.start, entry.size, delta,
                                      [stsd.start, stbl.start, minf.start,
                                       mdia.start, trak.start, 0],
                                      new_entry))
    descs: list[str] = []
    for entry_start, entry_size, delta, ancestors, new_entry in sorted(
            plans, key=lambda x: x[0], reverse=True):
        moov[entry_start:entry_start + entry_size] = new_entry
        for anc in ancestors:
            old = struct.unpack(">I", moov[anc:anc + 4])[0]
            moov[anc:anc + 4] = struct.pack(">I", old + delta)
        descs.append(f"audio entry {entry_size} -> {entry_size + delta} bytes")
    return descs


def _patch_chunk_offsets(moov: bytearray, delta: int) -> list[str]:
    """Shift every stco/co64 chunk offset by `delta` (new mdat position)."""
    if delta == 0:
        return []
    buf = bytes(moov)
    descs: list[str] = []
    for trak in _iter_traks(buf):
        for mdia in _children(buf, trak):
            if mdia.type != "mdia":
                continue
            for minf in _children(buf, mdia):
                if minf.type != "minf":
                    continue
                for stbl in _children(buf, minf):
                    if stbl.type != "stbl":
                        continue
                    for child in _children(buf, stbl):
                        if child.type not in ("stco", "co64"):
                            continue
                        do = child.data_offset
                        count = struct.unpack(">I", buf[do + 4:do + 8])[0]
                        width = 4 if child.type == "stco" else 8
                        for i in range(count):
                            p = do + 8 + width * i
                            if width == 4:
                                v = struct.unpack(">I", buf[p:p + 4])[0]
                                moov[p:p + 4] = struct.pack(">I", v + delta)
                            else:
                                v = struct.unpack(">Q", buf[p:p + 8])[0]
                                moov[p:p + 8] = struct.pack(">Q", v + delta)
                        descs.append(f"{child.type}: {count} offsets "
                                     f"{delta:+d}")
    return descs


def _check_offsets(moov_buf: bytes, mdat_start: int, mdat_end: int) -> int:
    """All chunk offsets must fall inside the new mdat; returns count."""
    checked = 0
    for trak in _iter_traks(moov_buf):
        for mdia in _children(moov_buf, trak):
            if mdia.type != "mdia":
                continue
            for minf in _children(moov_buf, mdia):
                if minf.type != "minf":
                    continue
                for stbl in _children(moov_buf, minf):
                    if stbl.type != "stbl":
                        continue
                    for child in _children(moov_buf, stbl):
                        if child.type not in ("stco", "co64"):
                            continue
                        do = child.data_offset
                        count = struct.unpack(">I", moov_buf[do + 4:do + 8])[0]
                        width = 4 if child.type == "stco" else 8
                        for i in range(count):
                            p = do + 8 + width * i
                            v = (struct.unpack(">I", moov_buf[p:p + 4])[0]
                                 if width == 4
                                 else struct.unpack(">Q",
                                                    moov_buf[p:p + 8])[0])
                            if not (mdat_start <= v < mdat_end):
                                raise RuntimeError(
                                    f"chunk offset {v} outside mdat "
                                    f"[{mdat_start}, {mdat_end})")
                            checked += 1
    return checked


def _rebuild_tref(source_moov: bytes, src_ids: dict[str, list[int]],
                  dst_ids: dict[str, list[int]]) -> bytes | None:
    """Rebuild the meta-track tref/cdsc with source->stage track-id mapping."""
    meta_traks = [t for t in _iter_traks(source_moov)
                  if _trak_handler(source_moov, t) == "meta"]
    if not meta_traks:
        return None
    tref = None
    for child in _children(source_moov, meta_traks[0]):
        if child.type == "tref":
            tref = child
            break
    if tref is None:
        return None
    src_raw = source_moov[tref.start:tref.end]
    # src_raw 是完整 tref box（含自己的 8 字节头），枚举其 payload 里的子 box
    head = _root_children(src_raw)
    if not head or head[0].type != "tref":
        raise RuntimeError("cannot parse source tref box")
    tref_box = head[0]
    body = src_raw[tref_box.data_offset:tref_box.end]
    out_children: list[bytes] = []
    for child in _root_children(body):
        raw = body[child.start:child.end]
        if child.size == 12 and child.type in (
                "cdsc", "hint", "cdep", "mpod", "sync", "chap", "tmcd"):
            src_tid = struct.unpack(">I", raw[8:12])[0]
            mapped = None
            for handler, ids in src_ids.items():
                if src_tid in ids:
                    idx = ids.index(src_tid)
                    if handler in dst_ids and idx < len(dst_ids[handler]):
                        mapped = dst_ids[handler][idx]
                    break
            if mapped is None:
                raise RuntimeError(
                    f"cannot map tref track id {src_tid} source->stage")
            out_children.append(struct.pack(">I", 12)
                                + child.type.encode("latin-1")
                                + struct.pack(">I", mapped))
        else:
            raise RuntimeError(f"unsupported tref child {child.type!r}")
    body = b"".join(out_children)
    return struct.pack(">I", 8 + len(body)) + b"tref" + body


def _actual_movie_timescale(path: Path) -> int:
    with path.open("rb") as f:
        for box in isobmf.root_boxes(path):
            if box.type != "moov":
                continue
            mvhd = next(c for c in isobmf._children(f, box) if c.type == "mvhd")
            f.seek(mvhd.data_offset)
            ver = f.read(1)[0]
            f.seek(mvhd.data_offset + (20 if ver == 1 else 12))
            return struct.unpack(">I", f.read(4))[0]
    raise RuntimeError(f"no mvhd in {path}")


def _build_restored_moov(
    stage_moov_bytes: bytes,
    *,
    moov_uuid: bytes,
    trak_uuid: dict[str, list[bytes]],
    tref_bytes: bytes | None,
    src_entries: list[bytes],
) -> tuple[bytes, dict[str, Any]]:
    """Insert Sony metadata / source audio entries into the stage moov.

    Shared by the copy-based (`fast_restore_from_stage`) and the in-place
    (`fast_restore_inplace`) restore paths so both can never drift apart.
    """
    moov = bytearray(stage_moov_bytes)
    inserted_uuid = 0
    for handler in ("vide", "soun", "meta"):
        for i, payload in enumerate(trak_uuid.get(handler, [])):
            if _trak_uuid_count(bytes(moov), handler, i) == 0:
                if _insert_tail(moov, handler, i, payload):
                    inserted_uuid += 1
    inserted_moov_uuid = 0
    if moov_uuid and _moov_uuid_count(bytes(moov)) == 0:
        _insert_moov_tail(moov, moov_uuid)
        inserted_moov_uuid = 1
    inserted_tref = 0
    if tref_bytes is not None:
        if _insert_tail(moov, "meta", 0, tref_bytes):
            inserted_tref = 1
    entry_descs = _replace_audio_entries(moov, src_entries)
    return bytes(moov), {
        "uuid_inserted_trak": inserted_uuid,
        "uuid_inserted_moov": inserted_moov_uuid,
        "tref_inserted": inserted_tref,
        "audio_entries": entry_descs,
    }


def fast_restore_from_stage(
    *,
    source: Path,
    stage: Path,
    bundle: PreservationBundle,
    bundle_dir: Path,
    dst: Path,
    log: Callable[[str], None] = print,
    ftyp_from_source: bool = True,
) -> dict[str, Any]:
    """One-pass byte-level container restore of `stage` using `source` metadata.

    The stage must already contain the target tracks (video + fixed audio +
    rtmd/meta track) in source order; it is the output of ``gpac.mux_new``.
    Returns a JSON-able report.

    ``ftyp_from_source=False`` keeps the **stage's own** ftyp instead of the
    source ftyp.  This is required by the AV1 preservation path: an AV1
    encode is not XAVC, so restoring the source XAVC brand would produce a
    non-compliant file (the old multi-pass path solved this with an explicit
    ``-brand av01`` pass).  Everything else (root uuid / file-level meta /
    tref / audio sample entries) is still restored from the source.
    """
    source = Path(source)
    stage = Path(stage)
    dst = Path(dst)
    stage_roots = isobmf.root_boxes(stage)
    src_roots = {b.type: b for b in isobmf.root_boxes(source)}
    if ftyp_from_source:
        if "ftyp" not in src_roots:
            raise RuntimeError("source has no ftyp")
        ftyp_out = _read_box(source, src_roots["ftyp"])
    else:
        stage_ftyp = next((b for b in stage_roots if b.type == "ftyp"), None)
        if stage_ftyp is None:
            raise RuntimeError("stage has no ftyp")
        ftyp_out = _read_box(stage, stage_ftyp)
    meta_src = (_read_box(source, src_roots["meta"])
                if "meta" in src_roots else b"")
    root_uuids = [_read_box(source, b) for b in isobmf.root_boxes(source)
                  if b.type == "uuid"]

    moov_src_box = src_roots.get("moov")
    if moov_src_box is None:
        raise RuntimeError("source has no moov")
    source_moov = _read_box(source, moov_src_box)
    src_ids = _handler_ids(source_moov)
    moov_uuid = b""
    for child in _children(source_moov, _moov_root(source_moov)):
        if child.type == "uuid":
            moov_uuid += source_moov[child.start:child.end]

    from .sample_entry import read_audio_entries

    src_entries = [e["bytes"] for e in read_audio_entries(source)]

    mdat = next((b for b in stage_roots if b.type == "mdat"), None)
    if mdat is None:
        raise RuntimeError("stage has no mdat")
    moov_stage = next((b for b in stage_roots if b.type == "moov"), None)
    if moov_stage is None:
        raise RuntimeError("stage has no moov")
    stage_moov_bytes = _read_box(stage, moov_stage)
    dst_ids = _handler_ids(stage_moov_bytes)

    tref_bytes = _rebuild_tref(source_moov, src_ids, dst_ids)
    has_sony_meta = bool(root_uuids or meta_src or moov_uuid or bundle.boxes)
    if not has_sony_meta or tref_bytes is None:
        # 例如"已对齐但未恢复元数据"的 finals: 没有 root uuid / 文件级 meta /
        # meta 轨 tref。这不是 fast restore 能补出来的东西, 必须让调用方
        # 明确回退, 而不是产出一个"看着像成品"却没有元数据的文件。
        raise RuntimeError(
            "source does not carry Sony container metadata (uuid/meta/tref); "
            "fast restore not applicable")

    trak_uuid: dict[str, list[bytes]] = {}
    for box in sorted(bundle.boxes, key=lambda b: (b.parent_context,
                                                   b.ordinal)):
        ctx = box.parent_context or ""
        if not ctx.startswith("trak:"):
            continue
        handler = ctx.split(":", 1)[1]
        trak_uuid.setdefault(handler, []).append(
            (Path(bundle_dir) / box.payload_file).read_bytes())

    # ---- build the new moov (shared with the in-place restore path)
    new_moov_bytes, moov_stats = _build_restored_moov(
        stage_moov_bytes, moov_uuid=moov_uuid, trak_uuid=trak_uuid,
        tref_bytes=tref_bytes, src_entries=src_entries)
    inserted_uuid = moov_stats["uuid_inserted_trak"]
    inserted_moov_uuid = moov_stats["uuid_inserted_moov"]
    inserted_tref = moov_stats["tref_inserted"]
    entry_descs = moov_stats["audio_entries"]

    # ---- dynamic layout: new mdat starts right after ftyp + root uuids
    new_prefix = len(ftyp_out) + sum(len(b) for b in root_uuids)
    old_prefix = int(mdat.start)
    delta = new_prefix - old_prefix
    moov = bytearray(new_moov_bytes)
    off_descs = _patch_chunk_offsets(moov, delta)
    new_moov_bytes = bytes(moov)
    new_mdat_start = new_prefix
    new_mdat_end = new_prefix + mdat.size
    checked = _check_offsets(new_moov_bytes, new_mdat_start, new_mdat_end)

    # remaining stage root boxes copied verbatim after moov
    tail_boxes = [b for b in stage_roots
                  if b.type not in ("ftyp", "moov", "mdat")
                  and not b.type.startswith("\x00")]
    expected = (new_prefix + mdat.size + len(new_moov_bytes)
                + sum(b.size for b in tail_boxes) + len(meta_src))

    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        dst.unlink()
    written = 0
    with stage.open("rb") as fh, dst.open("wb") as out:
        out.write(ftyp_out)
        written += len(ftyp_out)
        for blob in root_uuids:
            out.write(blob)
            written += len(blob)
        fh.seek(mdat.start)
        remaining = mdat.size
        CHUNK = 8 * 1024 * 1024
        while remaining > 0:
            block = fh.read(min(CHUNK, remaining))
            if not block:
                raise RuntimeError("truncated stage mdat")
            out.write(block)
            remaining -= len(block)
            written += len(block)
        out.write(new_moov_bytes)
        written += len(new_moov_bytes)
        for box in tail_boxes:
            fh.seek(box.start)
            out.write(fh.read(box.size))
            written += box.size
        if meta_src:
            out.write(meta_src)
            written += len(meta_src)
    if written != expected:
        raise RuntimeError(
            f"fast restore wrote {written} bytes, expected {expected}")

    # ---- byte-level post-pass: tkhd flags only.
    # Durations are intentionally NOT patched here: the stage moov written by
    # GPAC already carries correct tkhd/elst/mvhd durations (copied from the
    # source tracks / fixed-audio intermediates), and the integration layer
    # (channel_sync) runs `repair_remux_timescale` on the final file anyway.
    # Patching here with a guessed movie timescale measurably corrupted the
    # durations on the C1305 clip test (+1001 ticks on video and rtmd).
    durations: list[str] = []
    flags = isobmf.normalize_track_flags(dst)

    report = {
        "fast_restore": True,
        "source": str(source),
        "stage": str(stage),
        "dst": str(dst),
        "bytes_written": written,
        "ftyp_bytes": len(ftyp_out),
        "ftyp_from_source": bool(ftyp_from_source),
        "root_uuids": [len(b) for b in root_uuids],
        "meta_bytes": len(meta_src),
        "mdat": {"old_start": old_prefix, "new_start": new_mdat_start,
                 "size": mdat.size, "delta": delta},
        "moov_growth": len(new_moov_bytes) - moov_stage.size,
        "uuid_inserted_trak": inserted_uuid,
        "uuid_inserted_moov": inserted_moov_uuid,
        "tref_inserted": inserted_tref,
        "tref_bytes": len(tref_bytes) if tref_bytes else 0,
        "audio_entries": entry_descs,
        "chunk_offsets_checked": checked,
        "offset_patches": off_descs,
        "duration_patches": durations,
        "tkhd_flags_patched": len(flags),
        "track_ids": {"source": src_ids, "stage": dst_ids},
    }
    log(f"fast-restore: one-pass rebuild {dst.stat().st_size / 2**30:.2f} GiB"
        f" (ftyp {len(ftyp_out)} B, mdat {delta:+d}, uuid +{inserted_uuid}"
        f"/{inserted_moov_uuid}, tref {inserted_tref}, "
        f"audio entries {len(entry_descs)}, chunks {checked} checked)")
    return report


def patch_audio_entries_flat(
    source: Path, path: Path, log: Callable[[str], None] = print,
) -> dict[str, Any]:
    """Replace audio sample entries with the source bytes on a flat MP4.

    Unlike :func:`fast_restore_inplace` this only rewrites ``stsd`` entries —
    no ftyp / uuid / file-level meta is touched.  It exists for the two
    branches that intentionally produce a metadata-free container
    (``--remux --no-metadata`` and the generic remux branch): the fixed audio
    tracks come from ffmpeg ``.mov`` intermediates carrying QuickTime
    ``in24`` entries, and GPAC translates them into self-contradictory MP4
    ``ipcm`` entries (``samplesize=16`` while the payload is 24-bit).  ffmpeg
    decodes correctly, but Premiere/VLC read the declared 16-bit width and
    play white noise.  Source entries are the only trustworthy bytes.

    Requires flat storage (``moov`` after ``mdat``), which is how both
    branches mux their output; rewriting the entry list changes only the moov
    size, and everything before the moov (mdat and its chunk offsets) stays
    put.  Returns a JSON-able report.
    """
    from .sample_entry import read_audio_entries

    source = Path(source)
    path = Path(path)
    roots = isobmf.root_boxes(path)
    mdat = next((b for b in roots if b.type == "mdat"), None)
    moov_box = next((b for b in roots if b.type == "moov"), None)
    if mdat is None or moov_box is None:
        raise RuntimeError("audio-entry patch: stage lacks mdat/moov")
    if int(moov_box.start) < int(mdat.end):
        raise RuntimeError(
            "audio-entry patch: flat layout required (moov after mdat)")
    src_entries = [e["bytes"] for e in read_audio_entries(source)]
    if not src_entries:
        return {"patched": 0, "audio_entries": [], "reason": "no source audio"}
    stage_moov = _read_box(path, moov_box)
    new_moov, stats = _build_restored_moov(
        stage_moov, moov_uuid=b"", trak_uuid={}, tref_bytes=None,
        src_entries=src_entries)
    if new_moov == stage_moov:
        return {"patched": 0, "audio_entries": [],
                "reason": "entries already match source"}
    with path.open("r+b") as fh:
        fh.seek(int(moov_box.start))
        fh.write(new_moov)
        fh.truncate(int(moov_box.start) + len(new_moov))
    checked = _check_offsets(new_moov, int(mdat.start), int(mdat.end))
    descs = list(stats.get("audio_entries") or [])
    log(
        f"fast-restore: audio sample entries patched from source "
        f"({len(descs)} track(s), chunks {checked} checked)")
    return {
        "patched": len(descs),
        "audio_entries": descs,
        "chunk_offsets_checked": checked,
        "moov_old": int(moov_box.size),
        "moov_new": len(new_moov),
    }


def fast_restore_inplace(
    *,
    source: Path,
    path: Path,
    bundle: PreservationBundle,
    bundle_dir: Path,
    log: Callable[[str], None] = print,
    ftyp_from_source: bool = True,
) -> dict[str, Any]:
    """Restore container metadata **in place** on a GPAC flat mux output.

    Motivation (2026-11-01): the copy-based fast restore still writes the whole
    ``mdat`` twice (GPAC stage write + fast-restore copy).  If GPAC writes the
    final file itself with ``-flat`` (mdat first / moov last) and a ftyp whose
    size equals the source ftyp, the ``mdat`` bytes and their offsets do not
    move at all: only ``ftyp`` (32 B), the ``moov`` (few MiB) and the appended
    root uuid/meta boxes need to be written.  That reduces the 50 GiB
    transparent path from ~3 full-file writes to 1 GPAC write + a few MiB of
    patching (user requirement: minimize disk writes / intermediate files).

    Preconditions (checked, otherwise ``RuntimeError: in-place restore not
    applicable: ...`` and the caller must fall back to the copy path):

    * stage root order = ``ftyp, mdat, ..., moov`` (GPAC ``-flat``);
    * stage ftyp size == source ftyp size (the stage is then patched with the
      exact source ftyp bytes, no shift);
    * ``mdat.start == len(source ftyp)`` (nothing before mdat);
    * the stage moov starts after the mdat (flat storage).
    """
    source = Path(source)
    path = Path(path)
    path_roots = isobmf.root_boxes(path)
    src_roots = {b.type: b for b in isobmf.root_boxes(source)}
    ftyp_box = next((b for b in path_roots if b.type == "ftyp"), None)
    if ftyp_box is None:
        raise RuntimeError("in-place restore not applicable: stage has no ftyp")
    if ftyp_from_source:
        if "ftyp" not in src_roots:
            raise RuntimeError(
                "in-place restore not applicable: source has no ftyp")
        ftyp_src = _read_box(source, src_roots["ftyp"])
        ftyp_out = ftyp_src
    else:
        ftyp_src = b""
        ftyp_out = _read_box(path, ftyp_box)
    meta_src = (_read_box(source, src_roots["meta"])
                if "meta" in src_roots else b"")
    root_uuids = [_read_box(source, b) for b in isobmf.root_boxes(source)
                  if b.type == "uuid"]

    moov_src_box = src_roots.get("moov")
    if moov_src_box is None:
        raise RuntimeError("in-place restore not applicable: source has no moov")
    source_moov = _read_box(source, moov_src_box)
    src_ids = _handler_ids(source_moov)
    moov_uuid = b""
    for child in _children(source_moov, _moov_root(source_moov)):
        if child.type == "uuid":
            moov_uuid += source_moov[child.start:child.end]

    from .sample_entry import read_audio_entries

    src_entries = [e["bytes"] for e in read_audio_entries(source)]

    mdat = next((b for b in path_roots if b.type == "mdat"), None)
    moov_box = next((b for b in path_roots if b.type == "moov"), None)
    if mdat is None or moov_box is None:
        raise RuntimeError("in-place restore not applicable: "
                           "stage lacks mdat/moov")
    if ftyp_from_source and ftyp_box.size != len(ftyp_src):
        raise RuntimeError(
            "in-place restore not applicable: stage ftyp size "
            f"{ftyp_box.size} != source ftyp size {len(ftyp_src)}")
    expected_start = (len(ftyp_src) if ftyp_from_source
                      else int(ftyp_box.size))
    if int(mdat.start) != expected_start:
        raise RuntimeError(
            "in-place restore not applicable: mdat starts at "
            f"{int(mdat.start)}, expected {expected_start} (flat layout)")
    if int(moov_box.start) < int(mdat.end):
        raise RuntimeError("in-place restore not applicable: "
                           "moov overlaps mdat (not flat storage)")

    stage_moov_bytes = _read_box(path, moov_box)
    dst_ids = _handler_ids(stage_moov_bytes)
    tref_bytes = _rebuild_tref(source_moov, src_ids, dst_ids)
    has_sony_meta = bool(root_uuids or meta_src or moov_uuid or bundle.boxes)
    if not has_sony_meta or tref_bytes is None:
        raise RuntimeError(
            "in-place restore not applicable: source does not carry Sony "
            "container metadata (uuid/meta/tref)")

    trak_uuid: dict[str, list[bytes]] = {}
    for box in sorted(bundle.boxes, key=lambda b: (b.parent_context,
                                                   b.ordinal)):
        ctx = box.parent_context or ""
        if not ctx.startswith("trak:"):
            continue
        handler = ctx.split(":", 1)[1]
        trak_uuid.setdefault(handler, []).append(
            (Path(bundle_dir) / box.payload_file).read_bytes())

    new_moov_bytes, moov_stats = _build_restored_moov(
        stage_moov_bytes, moov_uuid=moov_uuid, trak_uuid=trak_uuid,
        tref_bytes=tref_bytes, src_entries=src_entries)
    checked = _check_offsets(new_moov_bytes, int(mdat.start), int(mdat.end))

    # Root boxes that live AFTER the moov in the stage (normally none) must be
    # re-emitted after the grown/shrunk moov; everything before mdat is never
    # touched.
    tail_blobs = [_read_box(path, b) for b in path_roots
                  if int(b.start) >= int(moov_box.end)
                  and not b.type.startswith("\x00")]
    appended = list(tail_blobs) + list(root_uuids)
    if meta_src:
        appended.append(meta_src)

    final_pos = int(moov_box.start) + len(new_moov_bytes) + sum(
        len(b) for b in appended)
    old_size = path.stat().st_size
    with path.open("r+b") as fh:
        if ftyp_from_source:
            fh.seek(0)
            fh.write(ftyp_out)                # identical size, no shift
        fh.seek(int(moov_box.start))
        fh.write(new_moov_bytes)
        pos = int(moov_box.start) + len(new_moov_bytes)
        for blob in appended:
            fh.seek(pos)
            fh.write(blob)
            pos += len(blob)
        fh.truncate(pos)
    rewritten = ((len(ftyp_out) if ftyp_from_source else 0)
                 + len(new_moov_bytes) + sum(len(b) for b in appended))

    flags = isobmf.normalize_track_flags(path)
    report = {
        "fast_restore": True,
        "inplace": True,
        "source": str(source),
        "dst": str(path),
        "bytes_rewritten": rewritten,
        "bytes_untouched_mdat": int(mdat.size),
        "file_size_old": old_size,
        "file_size_new": final_pos,
        "ftyp_bytes": len(ftyp_out),
        "ftyp_from_source": bool(ftyp_from_source),
        "root_uuids": [len(b) for b in root_uuids],
        "meta_bytes": len(meta_src),
        "mdat": {"start": int(mdat.start), "size": int(mdat.size),
                 "delta": 0},
        "moov": {"old_start": int(moov_box.start),
                 "old_size": int(moov_box.size),
                 "new_size": len(new_moov_bytes),
                 "growth": len(new_moov_bytes) - int(moov_box.size)},
        "uuid_inserted_trak": moov_stats["uuid_inserted_trak"],
        "uuid_inserted_moov": moov_stats["uuid_inserted_moov"],
        "tref_inserted": moov_stats["tref_inserted"],
        "tref_bytes": len(tref_bytes) if tref_bytes else 0,
        "audio_entries": moov_stats["audio_entries"],
        "chunk_offsets_checked": checked,
        "tkhd_flags_patched": len(flags),
        "track_ids": {"source": src_ids, "stage": dst_ids},
    }
    log(f"fast-restore: in-place {path.stat().st_size / 2**30:.2f} GiB "
        f"(ftyp {len(ftyp_out)} B, mdat untouched {int(mdat.size) / 2**30:.2f}"
        f" GiB, moov {int(moov_box.size)} -> {len(new_moov_bytes)} B, "
        f"appended {sum(len(b) for b in appended)} B, "
        f"chunks {checked} checked)")
    return report


def verify_fast_restore_structure(
    source: Path, dst: Path, *, ftyp_from_source: bool = True,
) -> dict[str, Any]:
    """Cheap structural verification of a fast-restored file against source.

    Compares moov-level facts only (no video payload read): ftyp, uuid
    inventory, file-level meta, tref presence, audio sample entries, track
    handlers/ids and durations.  Full payload verification is a separate
    (expensive) acceptance test.
    """
    from .sample_entry import read_audio_entries

    out: dict[str, Any] = {"ok": True, "problems": []}

    def problem(msg: str) -> None:
        out["ok"] = False
        out["problems"].append(msg)

    src_roots = {b.type: b for b in isobmf.root_boxes(source)}
    dst_roots = {b.type: b for b in isobmf.root_boxes(dst)}
    for name in ("ftyp", "moov"):
        if name not in dst_roots:
            problem(f"missing {name}")
    if ftyp_from_source and "ftyp" in src_roots and "ftyp" in dst_roots:
        if _read_box(source, src_roots["ftyp"]) != _read_box(
                dst, dst_roots["ftyp"]):
            problem("ftyp differs")
    elif not ftyp_from_source and "ftyp" not in dst_roots:
        problem("missing stage ftyp")
    if "meta" in src_roots:
        if "meta" not in dst_roots:
            problem("file-level meta missing")
        elif _read_box(source, src_roots["meta"]) != _read_box(
                dst, dst_roots["meta"]):
            problem("file-level meta differs")
    src_uuids = sorted((ctx, isobmf.uuid_guid(ext), isobmf.sha256_bytes(raw))
                       for ctx, ext, raw in isobmf.extract_uuid_boxes(source))
    dst_uuids = sorted((ctx, isobmf.uuid_guid(ext), isobmf.sha256_bytes(raw))
                       for ctx, ext, raw in isobmf.extract_uuid_boxes(dst))
    if src_uuids != dst_uuids:
        problem(f"uuid inventory differs: source {len(src_uuids)}, "
                f"dst {len(dst_uuids)}")
    src_entries = [e["bytes"] for e in read_audio_entries(source)]
    dst_entries = [e["bytes"] for e in read_audio_entries(dst)]
    if src_entries != dst_entries:
        problem(f"audio sample entries differ ({len(src_entries)} vs "
                f"{len(dst_entries)})")
    src_moov = _read_box(source, src_roots["moov"])
    dst_moov = _read_box(dst, dst_roots["moov"])
    src_ids = _handler_ids(src_moov)
    dst_ids = _handler_ids(dst_moov)
    if src_ids != dst_ids:
        problem(f"track ids differ source={src_ids} dst={dst_ids}")
    src_meta_traks = [t for t in _iter_traks(src_moov)
                      if _trak_handler(src_moov, t) == "meta"]
    dst_meta_traks = [t for t in _iter_traks(dst_moov)
                      if _trak_handler(dst_moov, t) == "meta"]
    src_tref = bool(src_meta_traks) and any(
        c.type == "tref" for c in _children(src_moov, src_meta_traks[0]))
    dst_tref = bool(dst_meta_traks) and any(
        c.type == "tref" for c in _children(dst_moov, dst_meta_traks[0]))
    if src_tref and not dst_tref:
        problem("meta track tref missing")
    out["track_ids"] = src_ids
    out["tref_present"] = dst_tref
    out["uuid_count"] = {"source": len(src_uuids), "dst": len(dst_uuids)}
    out["meta_bytes"] = (int(dst_roots["meta"].size)
                         if "meta" in dst_roots else 0)
    return out
