# -*- coding: utf-8 -*-
"""Lossless Sony XAVC remux mode.

The camera writes each clip into a 128 MiB media-data chunk.  When the
clip is shorter than the allocated chunk, the unused tail stays inside
``mdat`` (plus a small ``free`` box); a normal copy preserves it.  This
mode rewrites the ISOBMFF container with MP4Box's native track copy:
video, PCM audio and the Sony ``rtmd`` data track are copied bit-for-bit,
while sample tables/mdat are rebuilt without the dead padding.

Sony ``nrtm`` file-level meta, vendor uuid boxes, ``tref/cdsc`` and the
XAVC brands are restored through the existing preservation bundle, then
the result is validated against the source before it is placed.
"""
from __future__ import annotations

import json
import logging
import os
import shutil
import threading
import time
from collections import deque
from concurrent.futures import (
    FIRST_COMPLETED,
    ThreadPoolExecutor,
    as_completed,
    wait,
)
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from .cancel import CancelableThreadPoolExecutor
from .paths import VIDEO_EXTS, job_id_for, safe_unlink
from preservation import isobmf
from preservation.models import PreservationBundle
from preservation.sony import SonyPreservationBackend
from preservation.validate import compare

__all__ = ["RemuxResult", "remux_one", "remux_main"]


@dataclass
class RemuxResult:
    source: Path
    output: Path
    status: str
    source_size: int = 0
    output_size: int = 0
    saved_bytes: int = 0
    detail: str = ""
    report: dict[str, Any] | None = None


def _item_type_bytes_local(text: str) -> bytes | None:
    text = (text or "").strip()
    if not text:
        return None
    if len(text) == 8:
        try:
            return bytes.fromhex(text)
        except ValueError:
            return None
    if len(text) == 4:
        return text.encode("latin-1")
    return None


def remux_one(
    *,
    source: Path,
    dst: Path,
    work_dir: Path,
    gpac: Any,
    ffprobe: Path,
    log: Callable[[str], None],
    defer_check: bool = False,
    check_level: str = "basic",
    ffmpeg: Path | None = None,
    gyroflow: Path | None = None,
    no_metadata: bool = False,
    audio_sources: list[Path] | None = None,
) -> RemuxResult:
    """Remux one Sony file; returns a result.  Never modifies *source*.

    ``audio_sources``: channel-sync fixed per-stream audio intermediates
    (one per source audio track).  When given they replace the native audio
    tracks in the rebuilt container and the source sample entries/durations
    are restored byte-level before validation.
    """
    work_dir.mkdir(parents=True, exist_ok=True)
    dst.parent.mkdir(parents=True, exist_ok=True)
    bundle_dir = work_dir / "metadata"
    sony = SonyPreservationBackend(gpac, ffprobe)
    bundle = sony.extract(source, bundle_dir)

    if not bundle.tracks and not bundle.nrtm:
        raise RuntimeError(
            "not a Sony XAVC source (no rtmd track / nrtm meta); "
            "--remux only supports Sony camera files"
        )
    is_sony = (
        str(bundle.major_brand or "").upper() == "XAVC"
        or any(str(t.sample_entry_type).lower() == "rtmd"
               for t in bundle.tracks)
    )
    if not is_sony:
        raise RuntimeError(
            "not a Sony XAVC source (major brand "
            f"{bundle.major_brand!r}, no rtmd track); "
            "--remux only supports Sony camera files"
        )

    info_ts, tracks = gpac.parse_info(gpac.info(source))
    video_id = next(
        (t["id"] for t in tracks if t.get("handler") == "vide"), None
    )
    if not video_id:
        raise RuntimeError("source has no video track")

    movie_ts = bundle.movie_timescale or bundle.video_timescale or info_ts
    if movie_ts <= 0:
        raise RuntimeError("no movie timescale in source")
    gpac.movie_timescale = movie_ts

    adds = [f"{source}#{video_id}"]
    if audio_sources:
        if len(audio_sources) != len(bundle.audio_tracks):
            raise RuntimeError(
                f"audio_sources count {len(audio_sources)} != "
                f"source audio tracks {len(bundle.audio_tracks)}")
        for af in audio_sources:
            adds.append(f"{af}#audio")
    else:
        for at in bundle.audio_tracks:
            adds.append(f"{source}#{at.track_id}")
    if not no_metadata:
        for mt in bundle.tracks:
            adds.append(f"{source}#{mt.track_id}")

    final = work_dir / "final.mp4"
    safe_unlink(final)
    gpac.movie_timescale = movie_ts

    if no_metadata:
        log(
            "no-metadata: muxing video+audio only "
            "(dropping rtmd/nrtm/uuid/tref/brand metadata)")
        log(f"muxing native tracks with MP4Box ({len(adds)} track source(s))")
        gpac.mux_new(final, adds, flat=True)
    else:
        log(f"muxing native tracks with MP4Box ({len(adds)} track source(s))")
        from preservation.transparent_restore import restore_sony_container

        restored = restore_sony_container(
            source=source, adds=adds, dst=final, work_dir=work_dir,
            gpac=gpac, log=log, bundle=bundle, bundle_dir=bundle_dir,
        )
        if restored is None:
            log(
                "WARNING: source carries no Sony container metadata — "
                "plain mux, nothing to restore"
            )
            gpac.mux_new(final, adds, flat=True)

    if no_metadata:
        # native or fixed audio alike goes through GPAC's stsd rewrite; the
        # source entries are the only trustworthy PCM description here.
        if bundle.audio_tracks:
            _restore_audio_entries(source, final, log)
        if audio_sources:
            _repair_output_timescale(final, log)
    elif audio_sources:
        _finalize_audio_replaced(source, final, log)

    # Container creation times: GPAC stamps "now"; copy the source instead so
    # identical inputs produce byte-identical outputs (determinism).
    _normalize_creation_times(source, final, log)

    known_facts: dict[str, Any] = {}
    if bundle.tracks:
        known_facts["rtmd_sha256"] = bundle.tracks[0].samples_sha256
    if bundle.nrtm:
        known_facts.update(
            lens_sha256=bundle.nrtm.lens_profile_sha256,
            lens_size=bundle.nrtm.lens_profile_size,
            xml_sha256=bundle.nrtm.xml_sha256,
        )
    if defer_check:
        return RemuxResult(
            source=source, output=final, status="prepared",
            source_size=source.stat().st_size,
            output_size=final.stat().st_size,
            saved_bytes=source.stat().st_size - final.stat().st_size,
            report={
                "known_facts": known_facts,
                "check_level": check_level,
                "no_metadata": bool(no_metadata),
                "audio_replaced": bool(audio_sources),
            },
        )
    if no_metadata:
        report = _container_frame_check(
            source, final, ffprobe, log, require_no_metadata=True)
    else:
        log("validating source vs remuxed file (advanced)")
        report = compare(
            source, final, gpac, ffprobe, work_dir / "validate",
            known_facts=known_facts, level="advanced", codec="hevc",
        )
        summary = report.get("summary", {})
        if not report.get("structural_success") or any(
            summary.get(k, 0) for k in ("MODIFIED", "MISSING")
        ):
            raise RuntimeError(
                f"validation failed: {json.dumps(summary, ensure_ascii=False)}"
            )

    # final placement is atomic; source is untouched
    safe_unlink(dst)
    os.replace(final, dst)
    src_size = source.stat().st_size
    out_size = dst.stat().st_size
    report["remux"] = {
        "source_bytes": src_size,
        "output_bytes": out_size,
        "saved_bytes": src_size - out_size,
        "saved_pct": round((1 - out_size / src_size) * 100, 3)
        if src_size else 0,
        "audio_replaced": bool(audio_sources),
    }
    return RemuxResult(
        source=source, output=dst, status="done",
        source_size=src_size, output_size=out_size,
        saved_bytes=src_size - out_size, report=report,
    )


def _audio_entries_inconsistent(path: Path) -> list[tuple[int, str]]:
    """LPCM audio sample entries that are self-contradictory (white-noise risk)."""
    from preservation.sample_entry import (
        audio_entry_consistency,
        read_audio_entries,
    )

    lpcm = {"ipcm", "fpcm", "in24", "in32", "fl32", "fl64", "sowt", "twos"}
    bad: list[tuple[int, str]] = []
    for i, entry in enumerate(read_audio_entries(path)):
        rep = audio_entry_consistency(entry["bytes"])
        if rep.get("fourcc") in lpcm and not rep.get("consistent"):
            bad.append((i + 1, str(rep.get("problems"))))
    return bad


def _assert_audio_entries_faithful(
    source: Path, output: Path, log: Callable[[str], None]
) -> None:
    """Audio sample entries must be no worse than the source's.

    A **consistent** source sets the hard gate: the output must also be
    self-consistent.  That is the real white-noise defect (GPAC rewrites the
    fixed-audio intermediate's ``in24`` entry into an ``ipcm`` entry that
    declares 16-bit while the payload is 24-bit).

    Some sources are written by ffmpeg with an ``ipcm`` layout our parser
    cannot validate — the source itself is already the reference the user
    ships.  For those the only achievable contract is that the output entries
    are byte-identical to the source entries (a lossless copy), which is what
    we verify instead of pretending the source was validated.
    """
    from preservation.sample_entry import read_audio_entries

    src_entries = [e["bytes"] for e in read_audio_entries(source)]
    out_entries = [e["bytes"] for e in read_audio_entries(output)]
    if not out_entries:
        return
    src_ok = bool(src_entries) and not _audio_entries_inconsistent(source)
    if src_ok:
        bad = _audio_entries_inconsistent(output)
        if bad:
            raise RuntimeError(
                "audio sample entries are inconsistent (would play noise in "
                f"NLE/VLC): {bad}")
        log("audio sample entries: consistent (source-verified)")
        return
    if src_entries and src_entries == out_entries:
        log(
            "WARNING: source audio entries are non-standard (parser cannot "
            "validate them); output entries match source byte-for-byte"
        )
        return
    raise RuntimeError(
        "audio sample entries differ from a non-standard source "
        "(lossless audio-container contract violated)")


def _restore_audio_entries(
    source: Path, output: Path, log: Callable[[str], None]
) -> None:
    """Restore PCM audio sample entries from the source bytes.

    Order matters:
    1. source-entry patch (works when the entry size already matches);
    2. flat moov rewrite from source entries (no-metadata / generic branches,
       where the intermediate entry is a different size);
    3. bit-depth normalisation fallback.

    GPAC translates the ffmpeg ``.mov`` intermediates' QuickTime ``in24``
    entries into MP4 ``ipcm`` entries that declare 16-bit while the payload is
    24-bit.  ffmpeg decodes correctly but Premiere/VLC read white noise, so the
    source entries are the only trustworthy bytes.
    """
    try:
        from preservation.sample_entry import patch_audio_sample_entries

        rep = patch_audio_sample_entries(source, output, log=log)
        if not rep.get("ok"):
            log(
                "audio sample-entry patch not applied — "
                f"{rep.get('reason')}"
            )
    except Exception as exc:                       # noqa: BLE001
        log(f"WARNING: audio sample-entry patch failed: {exc}")

    if _audio_entries_inconsistent(output):
        try:
            from preservation.fast_restore import patch_audio_entries_flat

            frep = patch_audio_entries_flat(source, output, log=log)
            log(
                "audio sample entries restored from source (flat): "
                f"{frep.get('patched')} track(s)"
            )
        except Exception as exc:                   # noqa: BLE001
            log(f"WARNING: flat audio-entry restore failed: {exc}")

    if _audio_entries_inconsistent(output):
        try:
            from preservation.sample_entry import (
                normalise_audio_entry_bit_depth,
            )

            normalise_audio_entry_bit_depth(output, log=log)
        except Exception as exc:                   # noqa: BLE001
            log(f"WARNING: audio bit-depth normalisation failed: {exc}")
    bad = _audio_entries_inconsistent(output)
    if bad:
        log(f"WARNING: audio sample entries still inconsistent: {bad}")


def _normalize_creation_times(
    source: Path, output: Path, log: Callable[[str], None]
) -> None:
    """Make mvhd/tkhd/mdhd times deterministic (GPAC writes wall clock)."""
    try:
        from preservation.creation_times import normalize_creation_times

        normalize_creation_times(source, output, log=log)
    except Exception as exc:                       # noqa: BLE001
        log(f"WARNING: creation-time normalisation skipped: {exc}")


def _repair_output_timescale(
    output: Path, log: Callable[[str], None]
) -> None:
    """Re-derive tkhd/elst/mvhd durations from exact stts tables."""
    try:
        from core.channel_sync import repair_remux_timescale

        repair_remux_timescale(output, log=log)
    except Exception as exc:                       # noqa: BLE001
        log(f"WARNING: remux timescale repair failed: {exc}")


def _finalize_audio_replaced(
    source: Path, output: Path, log: Callable[[str], None]
) -> None:
    """Muxed channel-sync fixed audio: source entries + exact durations."""
    _restore_audio_entries(source, output, log)
    _repair_output_timescale(output, log)


def _source_kind(ffprobe: Path, source: Path) -> str:
    """Classify a remux source without importing the encoder batch layer."""
    from core.probe import probe_source

    try:
        _summary, streams = probe_source(ffprobe, source)
    except Exception:
        return "unknown"
    is_dji = False
    for st in streams:
        tag = str(st.get("codec_tag_string") or "").lower()
        if tag == "rtmd":
            return "sony"
        if tag in ("djmd", "dbgi", "tmcd"):
            is_dji = True
    return "dji" if is_dji else "unknown"


def _copy_joined_sidecars(
    first_segment: Path, dst: Path, log: Callable[[str], None]
) -> None:
    """Attach XML sidecars of the first split segment to the joined output."""
    try:
        candidates = list(first_segment.parent.glob(
            f"{first_segment.stem}*.xml"))
        candidates += list(first_segment.parent.glob(
            f"{first_segment.stem}*.XML"))
    except OSError:
        return
    seen: set[Path] = set()
    for side in candidates:
        if not side.is_file() or side in seen:
            continue
        seen.add(side)
        suffix = side.name[len(first_segment.stem):]
        target = dst.with_name(f"{dst.stem}{suffix}")
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(side, target)
            log(f"copied joined sidecar {side.name} -> {target.name}")
        except OSError as exc:
            log(f"WARNING: joined sidecar copy failed {side}: {exc}")


def _remux_dji_one(
    *,
    source: Path,
    dst: Path,
    work_dir: Path,
    gpac: Any,
    ffprobe: Path,
    level: str,
    gyroflow: Path | None,
    log: Callable[[str], None],
    defer_check: bool = False,
    no_metadata: bool = False,
    audio_sources: list[Path] | None = None,
    creation_source: Path | None = None,
) -> RemuxResult:
    """Lossless DJI container rebuild: native tracks copied, no video encode.

    With no_metadata=True only video+audio are copied; every djmd/dbgi/tmcd
    metadata/data track is dropped and validation becomes container/frame only.
    """
    from preservation import dji

    work_dir.mkdir(parents=True, exist_ok=True)
    dst.parent.mkdir(parents=True, exist_ok=True)
    movie_ts, tracks = dji.track_manifest(gpac, source)
    specs = dji.dji_track_specs(tracks)
    if specs["video_id"] is None:
        raise RuntimeError("DJI rebuild: source has no video track")
    if not specs["data_ids"] and not no_metadata:
        raise RuntimeError(
            "DJI rebuild: source has no djmd/dbgi/tmcd data track")
    adds = [f"{source}#{specs['video_id']}"]
    if audio_sources:
        if len(audio_sources) != len(specs["audio_ids"]):
            raise RuntimeError(
                f"audio_sources count {len(audio_sources)} != "
                f"source audio tracks {len(specs['audio_ids'])}")
        adds += [f"{af}#audio" for af in audio_sources]
    else:
        adds += [f"{source}#{aid}" for aid in specs["audio_ids"]]
    if not no_metadata:
        adds += [f"{source}#{did}" for did, _entry in specs["data_ids"]]
    video_entry = next(
        (str(t.get("entry") or "hvc1") for t in tracks
         if t.get("handler") == "vide"), "hvc1")

    final = work_dir / "final.mp4"
    safe_unlink(final)
    gpac.movie_timescale = movie_ts
    if no_metadata:
        log("DJI rebuild: no-metadata -> video+audio only "
            "(djmd/dbgi/tmcd dropped)")
    log(f"DJI rebuild: muxing {len(adds)} native track(s), no encode")
    gpac.mux_new(final, adds, flat=True)
    if audio_sources:
        _finalize_audio_replaced(source, final, log)
    _normalize_creation_times(creation_source or source, final, log)

    if defer_check:
        return RemuxResult(
            source=source, output=final, status="prepared",
            source_size=source.stat().st_size,
            output_size=final.stat().st_size,
            saved_bytes=source.stat().st_size - final.stat().st_size,
            report={
                "video_entry": video_entry,
                "check_level": level,
                "no_metadata": bool(no_metadata),
                "audio_replaced": bool(audio_sources),
            },
        )

    if no_metadata:
        report = _container_frame_check(
            source, final, ffprobe, log, require_no_metadata=True)
    else:
        log(f"DJI rebuild: validating ({level})")
        report = dji.run_dji_check(
            original=source,
            final=final,
            gpac=gpac,
            ffprobe=ffprobe,
            gyroflow=gyroflow,
            scratch=work_dir / "validate",
            level=level,
            video_entry=video_entry,
            video_reencoded=False,
            log=log,
        )
        summary = report.get("summary", {})
        if not report.get("structural_success") or any(
            summary.get(k, 0) for k in ("MODIFIED", "MISSING")
        ):
            raise RuntimeError(
                "DJI rebuild validation failed: "
                f"{json.dumps(summary, ensure_ascii=False)}")

    safe_unlink(dst)
    os.replace(final, dst)
    src_size = source.stat().st_size
    out_size = dst.stat().st_size
    report["remux"] = {
        "mode": "dji-join/rebuilt",
        "source_bytes": src_size,
        "output_bytes": out_size,
        "saved_bytes": src_size - out_size,
        "saved_pct": round((1 - out_size / src_size) * 100, 3)
        if src_size else 0,
        "check_level": level,
        "audio_replaced": bool(audio_sources),
    }
    return RemuxResult(
        source=source, output=dst, status="done",
        source_size=src_size, output_size=out_size,
        saved_bytes=src_size - out_size, report=report,
    )


def _classify_source(
    ffprobe: Path, source: Path
) -> tuple[str, list[dict[str, Any]]]:
    """Return ``(kind, streams)``; kind is sony / dji / unknown."""
    from core.probe import probe_source

    try:
        _summary, streams = probe_source(ffprobe, source)
    except Exception:
        return "unknown", []
    kind = "unknown"
    for st in streams:
        tag = str(st.get("codec_tag_string") or "").lower()
        if tag == "rtmd":
            return "sony", streams
        if tag in ("djmd", "dbgi", "tmcd"):
            kind = "dji"
    return kind, streams


def _sync_summary(rep: dict[str, Any]) -> dict[str, Any]:
    """Compact channel-sync block for the per-file remux report."""
    out: dict[str, Any] = {
        "status": rep.get("status"),
        "detail": rep.get("detail"),
        "anchor_stream": rep.get("anchor_stream"),
        "result_scope": rep.get("result_scope"),
        "file_copied": rep.get("file_copied"),
        "audio_files": [Path(p).name for p in rep.get("audio_files") or []],
        "fixed_files": [Path(p).name for p in rep.get("fixed_files") or []],
        "channels": [
            {
                "stream": c.get("stream"),
                "decision": c.get("decision"),
                "shift_samples": c.get("shift_samples"),
                "reason": c.get("reason"),
            }
            for c in (rep.get("channels") or [])
        ],
    }
    lt = rep.get("long_take")
    if lt:
        out["long_take"] = {
            "path": lt.get("path"),
            "reason": lt.get("reason"),
            "trigger": lt.get("trigger"),
            "rounds": lt.get("rounds"),
        }
    return out


def _stream_md5(ffmpeg: Path, path: Path, stream: str) -> str:
    """ffmpeg streamhash (packet payload md5) of one stream."""
    import subprocess

    proc = subprocess.run(
        [str(ffmpeg), "-v", "error", "-nostdin", "-i", str(path),
         "-map", f"0:{stream}", "-c", "copy",
         "-f", "streamhash", "-hash", "md5", "-"],
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, text=True, encoding="utf-8",
        errors="replace", check=False,
    )
    text = (proc.stdout or "").strip()
    if proc.returncode != 0 or "MD5=" not in text:
        raise RuntimeError(
            f"{path.name}: ffmpeg streamhash {stream} failed: "
            f"{(proc.stderr or text)[-200:]}")
    return text.rsplit("MD5=", 1)[1].strip().splitlines()[0]


def _generic_check(
    source: Path, output: Path, ffprobe: Path, ffmpeg: Path | None,
    log: Callable[[str], None], *, audio_replaced: bool,
) -> dict[str, Any]:
    """Hard validation for the generic (non Sony/DJI) remux branch.

    Video payload must be bit-identical (streamhash); audio must keep the
    same stream signature, and is byte-identical unless channel-sync
    replaced it.  A source without audio compares no audio hashes.
    """
    from core.probe import count_frames, probe_source

    if not output.is_file() or output.stat().st_size <= 0:
        raise RuntimeError("generic check: output missing/empty")
    if ffmpeg is None:
        raise RuntimeError("generic check: ffmpeg is required")
    s_frames, s_fps = count_frames(ffprobe, source)
    o_frames, o_fps = count_frames(ffprobe, output)
    if not s_frames or not o_frames or s_frames != o_frames:
        raise RuntimeError(
            f"generic check: frame count {s_frames} != {o_frames}")
    if s_fps and o_fps and s_fps != o_fps:
        raise RuntimeError(f"generic check: fps {s_fps} != {o_fps}")
    if _stream_md5(ffmpeg, source, "v:0") != _stream_md5(ffmpeg, output, "v:0"):
        raise RuntimeError("generic check: video packet payload changed")
    _s_sum, s_streams = probe_source(ffprobe, source)
    _o_sum, o_streams = probe_source(ffprobe, output)
    if len(s_streams) != len(o_streams):
        raise RuntimeError(
            f"generic check: stream count {len(s_streams)} != "
            f"{len(o_streams)}")
    s_audio = [st for st in s_streams if st.get("codec_type") == "audio"]
    o_audio = [st for st in o_streams if st.get("codec_type") == "audio"]
    if len(s_audio) != len(o_audio):
        raise RuntimeError(
            f"generic check: audio streams {len(s_audio)} != {len(o_audio)}")

    def sig(st: dict[str, Any]) -> tuple[Any, Any, Any]:
        return (st.get("codec_name"), st.get("sample_rate"),
                st.get("channels"))

    if [sig(st) for st in s_audio] != [sig(st) for st in o_audio]:
        raise RuntimeError("generic check: audio stream signature changed")
    if s_audio:
        _assert_audio_entries_faithful(source, output, log)
    if not audio_replaced:
        for i in range(len(s_audio)):
            if _stream_md5(ffmpeg, source, f"a:{i}") != _stream_md5(
                    ffmpeg, output, f"a:{i}"):
                raise RuntimeError(
                    f"generic check: audio stream {i} payload changed")
    log(
        f"generic check PASS: {o_frames} frames, "
        f"{len(s_audio)} audio stream(s), audio_replaced="
        f"{bool(audio_replaced)}")
    return {
        "status": "PASS",
        "mode": "generic",
        "summary": {
            "frames": o_frames,
            "fps": o_fps,
            "audio_streams": len(s_audio),
            "audio_replaced": bool(audio_replaced),
        },
        "structural_success": True,
    }


def _remux_generic_one(
    *,
    source: Path,
    dst: Path,
    work_dir: Path,
    gpac: Any,
    ffprobe: Path,
    ffmpeg: Path | None,
    log: Callable[[str], None],
    defer_check: bool = False,
    check_level: str = "basic",
    audio_sources: list[Path] | None = None,
) -> RemuxResult:
    """Lossless generic container rebuild (non Sony/DJI MP4/MOV).

    Native track copy for video/non-audio streams; channel-sync fixed audio
    tracks replace the source audio when given.  Only reachable through
    ``--remux --channel-sync``.  ``--no-metadata`` is intentionally ignored
    on this branch: there is no camera vendor metadata to strip and the
    non-audio tracks are part of the source.
    """
    from preservation.dji import track_manifest

    work_dir.mkdir(parents=True, exist_ok=True)
    dst.parent.mkdir(parents=True, exist_ok=True)
    movie_ts, tracks = track_manifest(gpac, source)
    ordered = sorted(tracks, key=lambda t: t.get("number", 0))
    video_id = next(
        (t["id"] for t in ordered if t.get("handler") == "vide"), None)
    if video_id is None:
        raise RuntimeError("generic remux: source has no video track")
    soun_ids = [t["id"] for t in ordered if t.get("handler") == "soun"]
    if audio_sources and len(audio_sources) != len(soun_ids):
        raise RuntimeError(
            f"audio_sources count {len(audio_sources)} != "
            f"source audio tracks {len(soun_ids)}")
    adds: list[str] = []
    k = 0
    for t in ordered:
        handler = t.get("handler")
        if handler == "vide":
            adds.append(f"{source}#video")
        elif handler == "soun":
            if audio_sources:
                adds.append(f"{audio_sources[k]}#audio")
                k += 1
            else:
                adds.append(f"{source}#{t['id']}")
        else:
            adds.append(f"{source}#{t['id']}")
    if audio_sources and k != len(audio_sources):
        raise RuntimeError("generic remux: audio track mapping mismatch")

    final = work_dir / "final.mp4"
    safe_unlink(final)
    gpac.movie_timescale = movie_ts
    log(f"generic remux: muxing {len(adds)} native track(s), no encode")
    gpac.mux_new(final, adds, flat=True)
    if audio_sources:
        _finalize_audio_replaced(source, final, log)
    _normalize_creation_times(source, final, log)

    if defer_check:
        return RemuxResult(
            source=source, output=final, status="prepared",
            source_size=source.stat().st_size,
            output_size=final.stat().st_size,
            saved_bytes=source.stat().st_size - final.stat().st_size,
            report={
                "kind": "generic",
                "check_level": check_level,
                "no_metadata": False,
                "audio_replaced": bool(audio_sources),
            },
        )

    report = _generic_check(
        source, final, ffprobe, ffmpeg, log,
        audio_replaced=bool(audio_sources))
    safe_unlink(dst)
    os.replace(final, dst)
    src_size = source.stat().st_size
    out_size = dst.stat().st_size
    report["remux"] = {
        "mode": "generic",
        "source_bytes": src_size,
        "output_bytes": out_size,
        "saved_bytes": src_size - out_size,
        "saved_pct": round((1 - out_size / src_size) * 100, 3)
        if src_size else 0,
        "check_level": check_level,
        "audio_replaced": bool(audio_sources),
    }
    return RemuxResult(
        source=source, output=dst, status="done",
        source_size=src_size, output_size=out_size,
        saved_bytes=src_size - out_size, report=report,
    )


def _sidecar_media(xml: Path) -> Path | None:
    """Media file a sidecar belongs to (longest stem prefix in the same dir)."""
    try:
        entries = list(xml.parent.iterdir())
    except OSError:
        return None
    best: Path | None = None
    for path in entries:
        if not path.is_file() or path.suffix.lower() not in VIDEO_EXTS:
            continue
        if xml.stem == path.stem or xml.stem.startswith(path.stem):
            if best is None or len(path.stem) > len(best.stem):
                best = path
    return best


def _copy_sidecars(
    input_root: Path,
    output_root: Path,
    log: Callable[[str], None],
    *,
    ffprobe: Path | None = None,
    skip_kinds: tuple[str, ...] = (),
) -> int:
    """Copy XML sidecars; optionally skip sidecars of Sony/DJI media.

    The generic remux branch ignores ``--no-metadata`` (there is no camera
    vendor metadata to strip), so XML sidecars of non-camera media must still
    be copied while Sony/DJI sidecars are dropped together with their
    metadata.  Classification is cached per media file because a folder can
    hold dozens of sidecars.
    """
    copied = 0
    kind_cache: dict[Path, str] = {}
    for src in input_root.rglob("*"):
        if not src.is_file() or src.suffix.lower() != ".xml":
            continue
        if skip_kinds:
            media = _sidecar_media(src)
            if media is not None:
                kind = kind_cache.get(media)
                if kind is None:
                    assert ffprobe is not None
                    kind, _streams = _classify_source(ffprobe, media)
                    kind_cache[media] = kind
                if kind in skip_kinds:
                    log(
                        f"no-metadata: sidecar skipped for {kind} media: "
                        f"{src.name}")
                    continue
        rel = src.relative_to(input_root)
        dst = output_root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        copied += 1
    log(f"copied {copied} XML sidecar(s)")
    return copied


class _RemuxSlots:
    """--jobs gate for actual remux work (not for async validation)."""

    def __init__(self, limit: int) -> None:
        self._cond = threading.Condition()
        self._limit = max(1, int(limit))
        self._active = 0

    def acquire(self) -> None:
        with self._cond:
            while self._active >= self._limit:
                self._cond.wait()
            self._active += 1

    def release(self) -> None:
        with self._cond:
            self._active = max(0, self._active - 1)
            self._cond.notify()

    def set_limit(self, limit: int) -> None:
        with self._cond:
            self._limit = max(1, int(limit))
            self._cond.notify_all()


def _container_frame_check(
    source: Path, output: Path, ffprobe: Path, log: Callable[[str], None],
    require_no_metadata: bool = False,
) -> dict[str, Any]:
    """--no-metadata remux check: container/frame validity only."""
    from core.probe import count_frames, probe_source

    if not output.is_file() or output.stat().st_size <= 0:
        raise RuntimeError("container check: output missing/empty")
    s_frames, s_fps = count_frames(ffprobe, source)
    o_frames, o_fps = count_frames(ffprobe, output)
    if not s_frames or not o_frames or s_frames != o_frames:
        raise RuntimeError(
            f"container check: frame count {s_frames} != {o_frames}")
    if s_fps and o_fps and s_fps != o_fps:
        raise RuntimeError(f"container check: fps {s_fps} != {o_fps}")

    metadata_tracks = []
    if require_no_metadata:
        _s, s_streams = probe_source(ffprobe, source)
        _o, o_streams = probe_source(ffprobe, output)
        metadata_tracks = [
            str(st.get("codec_tag_string") or "data")
            for st in o_streams
            if st.get("codec_type") == "data"
        ]
        if metadata_tracks:
            raise RuntimeError(
                "container check: metadata/data tracks remain after "
                f"--no-metadata: {metadata_tracks}")
        s_audio = sum(
            1 for st in s_streams if st.get("codec_type") == "audio")
        o_audio = sum(
            1 for st in o_streams if st.get("codec_type") == "audio")
        if s_audio and o_audio != s_audio:
            raise RuntimeError(
                f"container check: audio streams {o_audio} != {s_audio}")
        if s_audio:
            _assert_audio_entries_faithful(source, output, log)
    log(
        f"container/frame check PASS ({o_frames} frames, "
        f"metadata_tracks={metadata_tracks})"
    )
    return {
        "status": "PASS",
        "mode": "container-only",
        "summary": {"frames": o_frames, "fps": o_fps,
                    "metadata_tracks": metadata_tracks},
        "structural_success": True,
    }


def _validate_prepared(
    *,
    prepared: RemuxResult,
    kind: str,
    check_level: str,
    no_metadata: bool,
    ffprobe: Path,
    gpac: Any,
    ffmpeg: Path | None,
    gyroflow: Path | None,
    log: Callable[[str], None],
) -> dict[str, Any]:
    if kind == "generic":
        return _generic_check(
            prepared.source, prepared.output, ffprobe, ffmpeg, log,
            audio_replaced=bool(
                (prepared.report or {}).get("audio_replaced")),
        )
    if no_metadata:
        return _container_frame_check(
            prepared.source, prepared.output, ffprobe, log,
            require_no_metadata=True)
    if kind == "sony":
        from preservation.checker import run_checks

        facts = dict((prepared.report or {}).get("known_facts") or {})
        report = run_checks(
            original=prepared.source,
            final=prepared.output,
            gpac=gpac,
            ffprobe=ffprobe,
            level=check_level,
            gyroflow=gyroflow,
            work_dir=prepared.output.parent / "validate",
            known_facts=facts,
            codec="hevc",
            ffmpeg=ffmpeg,
            video_reencoded=False,
            log=log,
        )
    else:
        from preservation import dji

        vid_entry = str(
            (prepared.report or {}).get("video_entry") or "hvc1")
        report = dji.run_dji_check(
            original=prepared.source,
            final=prepared.output,
            gpac=gpac,
            ffprobe=ffprobe,
            gyroflow=gyroflow,
            scratch=prepared.output.parent / "validate",
            level=check_level,
            video_entry=vid_entry,
            video_reencoded=False,
            log=log,
        )
    summary = report.get("summary", {})
    if not report.get("structural_success") or any(
        summary.get(k, 0) for k in ("MODIFIED", "MISSING")
    ):
        raise RuntimeError(
            f"validation failed ({check_level}): "
            f"{json.dumps(summary, ensure_ascii=False)}")
    return report


def _place_prepared(prepared: RemuxResult, dst: Path) -> RemuxResult:
    safe_unlink(dst)
    os.replace(prepared.output, dst)
    src_size = prepared.source.stat().st_size
    out_size = dst.stat().st_size
    return RemuxResult(
        source=prepared.source, output=dst, status="done",
        source_size=src_size, output_size=out_size,
        saved_bytes=src_size - out_size,
        report=prepared.report,
    )


def remux_main(
    *,
    args: Any,
    input_root: Path,
    output_root: Path,
    ffprobe: Path,
    gpac: Any,
    script_dir: Path,
    gyroflow: Path | None = None,
    ffmpeg: Path | None = None,
    jobs: Any = "auto",
    channel_sync: bool = False,
    channel_sync_opts: dict[str, Any] | None = None,
) -> int:
    from core.paths import discover_sources

    output_root.mkdir(parents=True, exist_ok=True)
    logs_root = output_root / "logs"
    logs_root.mkdir(parents=True, exist_ok=True)
    total_log = logs_root / "total.log"
    logger = logging.getLogger("1kt.remux")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    fh = logging.FileHandler(total_log, encoding="utf-8")
    fh.setFormatter(logging.Formatter(
        "%(asctime)s | %(levelname)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    ))
    logger.addHandler(fh)
    sh = logging.StreamHandler()
    sh.setFormatter(fh.formatter)
    logger.addHandler(sh)

    def log(msg: str) -> None:
        logger.info(msg)

    check_level = str(getattr(args, "check", "basic")).lower()
    dj_join = bool(getattr(args, "dji_join", False))
    no_metadata = bool(getattr(args, "no_metadata", False))
    original_sources = discover_sources(input_root)
    sources = original_sources
    source_root = input_root
    dji_pipeline = None
    if dj_join:
        from core.dji_join import ProgressiveStager, detect_plan

        plan = detect_plan(input_root, original_sources, ffprobe, log=log)
        if plan.groups:
            staging_root = output_root / (
                f".dji_join_work_{time.strftime('%Y%m%d_%H%M%S')}_"
                f"{os.getpid()}"
            )
            dji_pipeline = ProgressiveStager(
                plan=plan,
                staging_root=staging_root,
                gpac=gpac,
                ffprobe=ffprobe,
                log=log,
                keep_temp=bool(getattr(args, "dji_join_keep_temp", False)),
                # Remux can rebuild several already-joined groups at once;
                # the join worker itself remains ordered/one-at-a-time.
                parallel_groups=True,
            )
            try:
                sources = dji_pipeline.prepare()
            except Exception as exc:                   # noqa: BLE001
                log(f"[DJI-JOIN] FATAL: staging failed: {exc}")
                try:
                    dji_pipeline.close(keep=True)
                except Exception:
                    pass
                logger.removeHandler(fh)
                fh.close()
                return 1
            source_root = staging_root
            log(
                f"DJI-JOIN input substitution | {len(plan.groups)} group(s), "
                f"progressive/parallel remux | staging={staging_root} | "
                f"first group joined"
            )
        else:
            log(
                "DJI-JOIN | no split recording detected; remuxing source files "
                "individually"
            )

    log(
        f"remux mode | input={input_root} | output={output_root} | "
        f"files={len(sources)} | check={check_level} | jobs={jobs} | "
        f"async-check=on | channel-sync={'on' if channel_sync else 'off'}"
    )
    if no_metadata:
        # generic ignores --no-metadata (mixed folders may still contain
        # generic MP4/MOV): copy only sidecars whose media is not Sony/DJI.
        if bool(channel_sync and ffmpeg is not None):
            sidecars = _copy_sidecars(
                input_root, output_root, log,
                ffprobe=ffprobe, skip_kinds=("sony", "dji"))
            log("no-metadata: XML sidecars copied for generic sources only")
        else:
            sidecars = 0
            log("no-metadata: XML sidecars are not copied")
    else:
        sidecars = _copy_sidecars(input_root, output_root, log)
    group_by_dest: dict[Path, Any] = {}
    if dji_pipeline is not None:
        group_by_dest = {
            dest.resolve(): group
            for dest, group in zip(dji_pipeline.group_dest, dji_pipeline.groups)
        }

    # --jobs: actual remux work slots.  Validation does not hold a slot; it
    # runs under one global verifier gate, exactly like the video pipeline.
    jobs_text = str(jobs).strip().lower()
    if jobs_text == "auto":
        fixed_jobs = None
    else:
        try:
            fixed_jobs = int(jobs_text)
            if fixed_jobs < 1:
                raise ValueError
        except (TypeError, ValueError):
            log(
                f"[FATAL] --jobs must be 'auto' or a positive integer "
                f"(got {jobs!r})")
            logger.removeHandler(fh)
            fh.close()
            return 2

    slots = _RemuxSlots(fixed_jobs if fixed_jobs is not None else 2)
    check_gate = threading.Semaphore(1)
    # --channel-sync: measurement/shift runs once per file, serialized by a
    # global gate because channel_sync spawns its own process pool.  Remux
    # slots (--jobs) stay independent, and the verifier stays single-slot.
    channel_sync_enabled = bool(channel_sync and ffmpeg is not None)
    if channel_sync and ffmpeg is None:
        log("[SYNC] WARNING: --channel-sync requires ffmpeg; audio alignment "
            "disabled")
    audio_gate = threading.Semaphore(1)
    keep_work = bool(getattr(args, "keep_work", False))
    if channel_sync_enabled:
        log("channel-sync: enabled (measurement serialized by global gate)")
    results: list[dict[str, Any]] = []
    results_lock = threading.Lock()

    def process_one(src: Path) -> dict[str, Any]:
        rel = src.relative_to(source_root)
        dst = output_root / rel
        if dji_pipeline is not None:
            try:
                dji_pipeline.ensure_ready(src)
            except Exception as exc:                # noqa: BLE001
                detail = f"DJI join failed: {exc}"
                log(f"[FAIL] {src.name} | {detail}")
                dji_pipeline.note_finished(src, "failed")
                return {"source": str(src), "output": "",
                        "status": "failed", "detail": detail}
            dji_pipeline.note_encode_started(src)
        if dst.is_file() and dst.stat().st_size > 0:
            log(f"[SKIP] {src.name} (exists)")
            if dji_pipeline is not None:
                dji_pipeline.note_finished(src, "skipped")
            return {"source": str(src), "output": str(dst),
                    "status": "skipped", "detail": ""}

        # Classify always (Sony / DJI / generic).  The generic branch is
        # reachable only through --remux --channel-sync on MP4/MOV inputs;
        # otherwise non Sony/DJI files keep the historical error surface.
        kind, streams = _classify_source(ffprobe, src)
        generic_ok = (
            channel_sync_enabled
            and kind == "unknown"
            and src.suffix.lower() in (".mp4", ".mov", ".m4v")
        )
        if kind == "unknown":
            kind = "generic" if generic_ok else "sony"

        work_dir = output_root / ".1ktwork" / job_id_for(src)
        file_log = logs_root / "files" / rel.parent / f"{rel.stem}.remux.log"
        file_log.parent.mkdir(parents=True, exist_ok=True)
        start = time.time()
        last_exc: Exception | None = None
        prepared = None

        # --channel-sync: measure/shift once per file (retries reuse the
        # fixed-audio intermediates).  Global audio gate: channel_sync has
        # its own process pool; --jobs may be >1.
        audio_sources: list[Path] | None = None
        sync_report: dict[str, Any] | None = None
        if channel_sync_enabled:
            try:
                from core.channel_sync import run_channel_sync

                with audio_gate:
                    sync_report = run_channel_sync(
                        source=src,
                        ffmpeg=ffmpeg,
                        work_dir=work_dir / "channel_sync",
                        streams=streams,
                        opts=channel_sync_opts,
                        log=lambda msg: log(f"[SYNC] {src.name} | {msg}"),
                        transparent=False,
                    )
                if sync_report.get("status") == "applied":
                    audio_sources = [
                        Path(p) for p in sync_report.get("audio_files") or []
                    ] or None
                    if audio_sources:
                        log(
                            f"[SYNC] {src.name} | applied: "
                            f"{len(audio_sources)} audio stream(s) replaced"
                        )
                else:
                    log(
                        f"[SYNC] {src.name} | {sync_report.get('status')}: "
                        f"{sync_report.get('detail')} — keeping source audio"
                    )
            except Exception as exc:                # noqa: BLE001
                log(f"[SYNC] {src.name} | channel-sync failed: {exc} — "
                    f"continuing without audio alignment")
                sync_report = {"status": "error", "detail": str(exc)}

        if channel_sync_enabled and kind == "generic":
            log(
                f"[WORK] {src.name} | generic branch (MP4/MOV, no camera "
                f"metadata; --no-metadata ignored)"
            )

        # DJI remuxes a staged joined file whose own container timestamps are
        # "now" (GPAC concat); use the first original segment as the source of
        # the deterministic creation times instead.
        creation_source: Path | None = None
        if kind == "dji" and dji_pipeline is not None:
            for dest, group in zip(dji_pipeline.group_dest,
                                   dji_pipeline.groups):
                try:
                    if Path(dest).resolve() == src.resolve():
                        creation_source = group.segments[0].path
                        break
                except OSError:
                    continue

        for attempt in (1, 2):
            try:
                log(
                    f"[WORK] {src.name} | kind={kind} | attempt {attempt}/2 "
                    f"| check={check_level}"
                )
                slots.acquire()
                try:
                    if kind == "dji":
                        prepared = _remux_dji_one(
                            source=src, dst=dst, work_dir=work_dir,
                            gpac=gpac, ffprobe=ffprobe,
                            level=check_level, gyroflow=gyroflow,
                            log=log, defer_check=True,
                            no_metadata=no_metadata,
                            audio_sources=audio_sources,
                            creation_source=creation_source,
                        )
                    elif kind == "generic":
                        prepared = _remux_generic_one(
                            source=src, dst=dst, work_dir=work_dir,
                            gpac=gpac, ffprobe=ffprobe, ffmpeg=ffmpeg,
                            log=log, defer_check=True,
                            check_level=check_level,
                            audio_sources=audio_sources,
                        )
                    else:
                        prepared = remux_one(
                            source=src, dst=dst, work_dir=work_dir,
                            gpac=gpac, ffprobe=ffprobe, log=log,
                            defer_check=True, check_level=check_level,
                            ffmpeg=ffmpeg, gyroflow=gyroflow,
                            no_metadata=no_metadata,
                            audio_sources=audio_sources,
                        )
                finally:
                    slots.release()

                log(f"[CHECK] waiting for verifier slot | {src.name}")
                check_gate.acquire()
                try:
                    report = _validate_prepared(
                        prepared=prepared, kind=kind,
                        check_level=check_level,
                        # generic branch ignores --no-metadata by design.
                        no_metadata=(no_metadata and kind != "generic"),
                        ffprobe=ffprobe, gpac=gpac,
                        ffmpeg=ffmpeg, gyroflow=gyroflow, log=log,
                    )
                finally:
                    check_gate.release()
                prepared.report = report
                result = _place_prepared(prepared, dst)
                elapsed = time.time() - start
                mode = {"dji": "dji-join/rebuilt",
                        "generic": "generic"}.get(kind, "sony-xavc")
                result.report["remux"] = {
                    "mode": mode,
                    "kind": kind,
                    "source_bytes": result.source_size,
                    "output_bytes": result.output_size,
                    "saved_bytes": result.saved_bytes,
                    "saved_pct": round(
                        (1 - result.output_size / result.source_size) * 100, 3
                    ) if result.source_size else 0,
                    "check_level": check_level,
                    "no_metadata": bool(no_metadata and kind != "generic"),
                    "audio_replaced": bool(audio_sources),
                    "sync_status": (
                        (sync_report or {}).get("status")
                        if channel_sync_enabled else None),
                    "attempt": attempt,
                }
                if sync_report is not None:
                    result.report["channel_sync"] = _sync_summary(sync_report)
                report_path = (
                    logs_root / "remux_reports" / f"{rel.stem}.json")
                report_path.parent.mkdir(parents=True, exist_ok=True)
                report_path.write_text(
                    json.dumps(result.report, ensure_ascii=False, indent=2)
                    + "\n", encoding="utf-8")
                file_log.write_text(
                    f"status=done\nelapsed_sec={elapsed:.3f}\n"
                    f"source_bytes={result.source_size}\n"
                    f"output_bytes={result.output_size}\n"
                    f"saved_bytes={result.saved_bytes}\n"
                    f"attempt={attempt}\n",
                    encoding="utf-8")
                log(
                    f"[OK] {src.name} | {result.source_size/1e6:.1f} -> "
                    f"{result.output_size/1e6:.1f} MB | saved "
                    f"{result.saved_bytes/1e6:.1f} MB | "
                    f"{elapsed:.1f}s | attempt {attempt}/2"
                )
                group = group_by_dest.get(src.resolve())
                if group is not None and group.segments and not no_metadata:
                    _copy_joined_sidecars(group.segments[0].path, dst, log)
                if dji_pipeline is not None:
                    dji_pipeline.note_finished(src, "done")
                if keep_work:
                    log(f"[KEEP-WORK] {work_dir}")
                else:
                    try:
                        shutil.rmtree(work_dir, ignore_errors=True)
                    except OSError:
                        pass
                return {"source": str(src), "output": str(dst),
                        "status": "done", "elapsed_sec": round(elapsed, 3),
                        "kind": kind,
                        "audio_replaced": bool(audio_sources),
                        "sync_status": (
                            (sync_report or {}).get("status")
                            if channel_sync_enabled else None),
                        "source_bytes": result.source_size,
                        "output_bytes": result.output_size,
                        "saved_bytes": result.saved_bytes}
            except Exception as exc:                    # noqa: BLE001
                last_exc = exc
                if prepared is not None:
                    safe_unlink(prepared.output)
                    prepared = None
                log(f"[CHECK-FAIL] {src.name} attempt {attempt}/2 | {exc}")
                if attempt == 1:
                    log(f"[RETRY] {src.name} | remux + check again")
                    continue
        detail = f"{type(last_exc).__name__}: {last_exc}"
        file_log.write_text(detail + "\n", encoding="utf-8")
        log(f"[FAIL] {src.name} | {detail}")
        if dji_pipeline is not None:
            dji_pipeline.note_finished(src, "failed")
        return {"source": str(src), "output": str(dst),
                "status": "failed", "detail": detail,
                "sync_status": (
                    (sync_report or {}).get("status")
                    if channel_sync_enabled else None)}

    failed = 0
    try:
        if fixed_jobs is not None:
            with CancelableThreadPoolExecutor(max_workers=fixed_jobs + 2) as ex:
                futures = [ex.submit(process_one, src) for src in sources]
                for fut in as_completed(futures):
                    rec = fut.result()
                    with results_lock:
                        results.append(rec)
                    if rec["status"] == "failed":
                        failed += 1
        else:
            from core.batch_hw import AdaptiveJobs

            ctrl = AdaptiveJobs(logger, start=2)
            pending = deque(sources)
            futures: dict[Any, Path] = {}
            last_wake = time.monotonic()
            with CancelableThreadPoolExecutor(max_workers=ctrl.cap + 2) as ex:
                while pending or futures:
                    target = max(1, ctrl.current) + 2
                    while pending and len(futures) < target:
                        nxt = pending.popleft()
                        futures[ex.submit(process_one, nxt)] = nxt
                    if not futures:
                        break
                    done, _ = wait(
                        tuple(futures), return_when=FIRST_COMPLETED)
                    now = time.monotonic()
                    dt = max(0.001, now - last_wake)
                    last_wake = now
                    for fut in done:
                        futures.pop(fut, None)
                        rec = fut.result()
                        with results_lock:
                            results.append(rec)
                        if rec["status"] == "failed":
                            failed += 1
                    next_jobs = ctrl.note_sample(len(done) / dt)
                    slots.set_limit(next_jobs)
                    log(
                        f"[ADAPTIVE remux] completion rate={len(done)/dt:.2f} "
                        f"files/s -> next slots={next_jobs}"
                    )
    finally:
        if dji_pipeline is not None:
            try:
                paths = dji_pipeline.write_report()
                log(f"[DJI-JOIN] reports | "
                    f"{paths.get('joined', paths.get('plan'))}")
            except Exception as exc:                    # noqa: BLE001
                log(f"WARNING: DJI join report failed: {exc}")
            keep = (
                bool(getattr(args, "dji_join_keep_temp", False))
                or failed > 0
                or dji_pipeline.error is not None
            )
            dji_pipeline.close(keep=keep)

    sync_statuses: dict[str, int] = {}
    for rec in results:
        status = rec.get("sync_status")
        if status:
            sync_statuses[str(status)] = sync_statuses.get(str(status), 0) + 1
    if channel_sync_enabled:
        log(
            "channel-sync summary | "
            + (" ".join(f"{k}={v}" for k, v in sorted(sync_statuses.items()))
               or "no file measured")
        )
    summary = {
        "mode": "remux",
        "input": str(input_root),
        "output": str(output_root),
        "files": len(sources),
        "failed": failed,
        "check_level": check_level,
        "jobs": jobs,
        "async_check": True,
        "channel_sync": bool(channel_sync),
        "channel_sync_statuses": sync_statuses,
        "keep_work": keep_work,
        "xml_sidecars": sidecars,
        "results": results,
    }
    if dji_pipeline is not None:
        summary["dji_join"] = {
            "groups": len(dji_pipeline.groups),
            "staging": str(dji_pipeline.root),
            "kept": bool(getattr(args, "dji_join_keep_temp", False)
                         or failed > 0),
        }
    (logs_root / "remux_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    log(f"Finished | done={len(sources)-failed} failed={failed}")
    logger.removeHandler(fh)
    fh.close()
    return 1 if failed else 0
