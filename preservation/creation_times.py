"""Copy source creation/modification times into a remuxed ISO-BMFF file.

GPAC writes the current wall clock into ``mvhd``/``tkhd``/``mdhd`` whenever it
builds a container.  A remux therefore changes ~28 bytes of the ``moov`` box on
every run even when the payload and every other box are byte-identical, which
makes whole-file SHA256 useless as a determinism check.  Copying the source's
times into the output fixes both problems at once:

* identical input -> byte-identical output (deterministic remux), and
* the output keeps the camera's real creation time instead of the time the
  batch happened to run.

Only in-place 4/8-byte patches are made; no box is added, removed or resized.
Tracks are matched by ``tkhd`` track ID with a positional fallback when a remux
renumbers tracks (e.g. ``--no-metadata`` dropping data tracks).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

_TIME_EPOCH_DOC = "seconds since 1904-01-01 (ISO/IEC 14496-12)"


def _iter_boxes(data: bytes, start: int, end: int) -> list[tuple[bytes, int, int, int]]:
    """``(type, body_index, box_end_index, header_len)`` for boxes in data."""
    out: list[tuple[bytes, int, int, int]] = []
    pos = start
    while pos + 8 <= end:
        size = int.from_bytes(data[pos:pos + 4], "big")
        box_type = data[pos + 4:pos + 8]
        header = 8
        if size == 1:
            if pos + 16 > end:
                break
            size = int.from_bytes(data[pos + 8:pos + 16], "big")
            header = 16
        elif size == 0:
            size = end - pos
        if size < header or pos + size > end:
            break
        out.append((box_type, pos + header, pos + size, header))
        pos += size
    return out


def _read_moov(path: Path) -> tuple[int, bytes]:
    """Return ``(moov_file_offset, moov_box_bytes)``; raise if there is none."""
    file_size = path.stat().st_size
    with path.open("rb") as fh:
        pos = 0
        while pos + 8 <= file_size:
            fh.seek(pos)
            head = fh.read(16)
            if len(head) < 8:
                break
            size = int.from_bytes(head[0:4], "big")
            box_type = head[4:8]
            header = 8
            if size == 1:
                if len(head) < 16:
                    break
                size = int.from_bytes(head[8:16], "big")
                header = 16
            elif size == 0:
                size = file_size - pos
            if size < header or pos + size > file_size:
                break
            if box_type == b"moov":
                fh.seek(pos)
                return pos, fh.read(size)
            pos += size
    raise RuntimeError(f"no moov box in {path.name}")


def _times_of_box(
    data: bytes, body: int, version: int
) -> tuple[int, int, int, int]:
    """``(creation, modification, width, version)``; offsets are relative."""
    width = 8 if version else 4
    creation = body + 4               # version(1) + flags(3)
    modification = creation + width
    return (
        int.from_bytes(data[creation:creation + width], "big"),
        int.from_bytes(data[modification:modification + width], "big"),
        width,
        version,
    )


def _parse(data: bytes, header: int) -> dict[str, Any]:
    """Parse mvhd + per-trak tkhd/mdhd time fields from a moov box buffer."""
    parsed: dict[str, Any] = {"mvhd": None, "tracks": []}
    for box_type, body, end, _hdr in _iter_boxes(data, header, len(data)):
        if box_type == b"mvhd":
            version = data[body]
            creation, modification, width, version = _times_of_box(
                data, body, version)
            parsed["mvhd"] = {
                "creation": creation, "modification": modification,
                "width": width, "version": version, "body": body,
            }
        elif box_type == b"trak":
            track: dict[str, Any] = {
                "id": None, "tkhd": None, "mdhd": None,
            }
            for child, cbody, cend, _chdr in _iter_boxes(data, body, end):
                if child == b"tkhd":
                    version = data[cbody]
                    creation, modification, width, version = _times_of_box(
                        data, cbody, version)
                    id_offset = cbody + 4 + width + width
                    track["id"] = int.from_bytes(
                        data[id_offset:id_offset + 4], "big")
                    track["tkhd"] = {
                        "creation": creation, "modification": modification,
                        "width": width, "version": version, "body": cbody,
                    }
                elif child == b"mdia":
                    for sub, sbody, _send, _shdr in _iter_boxes(
                            data, cbody, cend):
                        if sub == b"mdhd":
                            version = data[sbody]
                            creation, modification, width, version = (
                                _times_of_box(data, sbody, version))
                            track["mdhd"] = {
                                "creation": creation,
                                "modification": modification,
                                "width": width, "version": version,
                                "body": sbody,
                            }
            parsed["tracks"].append(track)
    return parsed


def _fmt(value: int) -> str:
    from datetime import datetime, timedelta, timezone

    try:
        return (
            datetime(1904, 1, 1, tzinfo=timezone.utc)
            + timedelta(seconds=value)
        ).strftime("%Y-%m-%d %H:%M:%S")
    except (OverflowError, ValueError):
        return str(value)


def _field_bytes(value: int, width: int) -> bytes | None:
    try:
        return int(value).to_bytes(width, "big")
    except OverflowError:
        return None


def normalize_creation_times(
    source: Path, output: Path, log: Callable[[str], None]
) -> int:
    """Copy source mvhd/tkhd/mdhd times into ``output`` (in place).

    Returns the number of patched time fields.  The caller decides whether a
    failure is fatal; production code wraps this in a warning-only try block.
    """
    try:
        src_is_output = source.resolve() == output.resolve()
    except OSError:
        src_is_output = False
    if src_is_output:
        return 0

    _, src_data = _read_moov(source)
    src = _parse(src_data, 8)
    if src.get("mvhd") is None:
        log(f"creation-times: source {source.name} has no mvhd; skipped")
        return 0

    out_start, out_data = _read_moov(output)
    out = _parse(out_data, 8)
    if out.get("mvhd") is None:
        raise RuntimeError("output has no mvhd box")

    patches: list[tuple[int, bytes]] = []

    def add(body: int, width: int, creation: int, modification: int) -> None:
        creation_bytes = _field_bytes(creation, width)
        modification_bytes = _field_bytes(modification, width)
        if creation_bytes is None or modification_bytes is None:
            log(
                f"creation-times: value {creation}/{modification} does not fit "
                f"{width} bytes; field skipped")
            return
        patches.append((body + 4, creation_bytes))
        patches.append((body + 4 + width, modification_bytes))

    out_mvhd = out["mvhd"]
    add(
        out_mvhd["body"], out_mvhd["width"],
        src["mvhd"]["creation"], src["mvhd"]["modification"],
    )

    src_tracks = [t for t in src["tracks"] if t.get("id") is not None]
    by_id = {t["id"]: t for t in src_tracks}
    used: set[int] = set()
    fallback = list(src_tracks)
    for out_track in out["tracks"]:
        track_id = out_track.get("id")
        matched = by_id.get(track_id)
        if matched is None:
            for candidate in fallback:
                if candidate["id"] not in used:
                    matched = candidate
                    break
        if matched is None:
            continue
        used.add(matched["id"])
        if matched.get("tkhd") and out_track.get("tkhd"):
            add(
                out_track["tkhd"]["body"], out_track["tkhd"]["width"],
                matched["tkhd"]["creation"], matched["tkhd"]["modification"],
            )
        if matched.get("mdhd") and out_track.get("mdhd"):
            add(
                out_track["mdhd"]["body"], out_track["mdhd"]["width"],
                matched["mdhd"]["creation"], matched["mdhd"]["modification"],
            )

    if not patches:
        return 0
    with output.open("r+b") as fh:
        for relative, blob in patches:
            fh.seek(out_start + relative)
            fh.write(blob)
    log(
        "creation-times: copied source mvhd/tkhd/mdhd times "
        f"(mvhd {_fmt(src['mvhd']['creation'])}, "
        f"tracks={[t['id'] for t in src_tracks]}, "
        f"{len(patches)} fields)")
    return len(patches)
