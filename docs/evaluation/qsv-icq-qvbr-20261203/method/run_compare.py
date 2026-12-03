#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""QSV HEVC ICQ vs QVBR pilot/full comparison.

Runs a fixed QSV profile over short representative clips, then compares:
  * ICQ quality ladder (rate is a result)
  * QVBR at target bitrates derived from the ICQ outputs

Outputs a resumable CSV/JSONL plus VMAF/PSNR/SSIM per encode.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MATRIX = Path(r"F:\x265-offline-matrix-20261123")
FFMPEG = Path(r"F:\1KeyTranscoder\tools\ffmpeg.exe")
FFPROBE = Path(r"F:\1KeyTranscoder\tools\ffprobe.exe")
QSV = Path(r"F:\1KeyTranscoder\tools\QSVEncC_8.26_x64\QSVEncC64.exe")
OUT = ROOT / "work" / "qsv-icq-qvbr"
RUN = OUT / "run"

sys.path.insert(0, str(MATRIX))
import analyze  # noqa: E402

ICQ_GRID = [18, 21, 24, 27]
QVBR_QUALITY = 18
QVBR_MULT = [1.00, 1.25]

BASE_QSV = [
    "--avhw", "--video-track", "1", "-c", "hevc", "--output-depth", "10",
    "--quality", "best", "--bframes", "16", "--ref", "16", "--b-pyramid",
    "--i-adapt", "--b-adapt", "--adapt-ltr", "--adapt-cqm", "--mbbrc",
    "--scenario-info", "archive", "--sao", "all", "--ctu", "64",
    "--tskip", "--weightp", "--weightb", "--hevc-gpb", "--aud",
    "--gop-len", "600", "--async-depth", "3", "--output-buf", "8",
]

SPECS = [
    ("dji_night", Path(r"I:\DJI_COMP\20261114"), 2),
    ("dji_day", Path(r"I:\DJI_COMP\20261115"), 2),
    ("dji_mixed", Path(r"I:\DJI_COMP\20261130"), 2),
    ("dji_mixed", Path(r"I:\DJI_COMP\20261201"), 1),
    ("dji_mixed", Path(r"I:\DJI_COMP\20261202"), 1),
    ("rec709_fixed", Path(r"I:\compact\20261126"), 2),
    ("rec709_fixed", Path(r"I:\compact\20261202"), 1),
    ("rec709_handheld", Path(r"F:\Pictures\2026\202610\20261024"), 2),
    ("rec709_event", Path(r"F:\Pictures\2026\202611\20261118"), 2),
    ("night_highiso", Path(r"F:\Pictures\2026\202609\20260919舞团"), 2),
]


@dataclass
class Sample:
    category: str
    source: Path


def probe_duration(path: Path) -> float:
    p = subprocess.run(
        [str(FFPROBE), "-v", "error", "-show_entries", "format=duration",
         "-of", "json", str(path)], capture_output=True, text=True,
        encoding="utf-8", errors="replace")
    try:
        return float(json.loads(p.stdout)["format"]["duration"])
    except Exception:
        return 0.0


def discover(limit: int) -> list[Sample]:
    out: list[Sample] = []
    for category, root, count in SPECS:
        if not root.is_dir():
            print(f"[MISS] {root}", flush=True)
            continue
        files = sorted(
            p for p in root.rglob("*")
            if p.is_file() and p.suffix.lower() in (".mp4", ".mov", ".m4v", ".mkv")
            and p.stat().st_size > 512 * 1024)
        for p in files[:count]:
            out.append(Sample(category, p))
    if limit > 0:
        out = out[:limit]
    return out


def _keyframe_near(src: Path, target: float) -> float:
    """Pick a real IDR near target so stream-copy starts decodable."""
    if target <= 0:
        return 0.0
    cmd = [str(FFPROBE), "-v", "error", "-select_streams", "v:0",
           "-skip_frame", "nokey", "-show_entries", "frame=pts_time",
           "-read_intervals", f"{target - 10:.3f}%+15",
           "-of", "csv=p=0", str(src)]
    p = subprocess.run(cmd, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=120)
    vals = []
    for line in (p.stdout or "").splitlines():
        try:
            vals.append(float(line.strip().strip(",")))
        except ValueError:
            pass
    vals = [v for v in vals if v >= 0]
    return min(vals, key=lambda v: abs(v - target)) if vals else target


def make_clip(src: Path, dst: Path) -> bool:
    if dst.is_file() and dst.stat().st_size > 0:
        return True
    dur = probe_duration(src)
    if dur <= 1.0:
        return False
    target = 30.0 if dur > 45 else 0.0
    start = _keyframe_near(src, target) if target else 0.0
    use = min(20.0, max(1.0, dur - start))
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name("source.trim.mp4")
    cmd = [str(FFMPEG), "-v", "error", "-y", "-ss", f"{start:.3f}",
           "-t", f"{use:.3f}", "-i", str(src), "-map", "0:v:0",
           "-an", "-sn", "-dn", "-c", "copy", str(tmp)]
    p = subprocess.run(cmd, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=600)
    if p.returncode != 0:
        print(f"[TRIM-FAIL] {src}: {p.stderr[-300:]}", flush=True)
        return False
    # Stream-copy trims can start on a negative B-frame PTS; QSV's avhw
    # reader then drops a whole second.  Re-mux with timestamps rebased.
    cmd2 = [str(FFMPEG), "-v", "error", "-y", "-i", str(tmp),
            "-map", "0:v:0", "-c", "copy", "-avoid_negative_ts", "make_zero",
            str(dst)]
    p2 = subprocess.run(cmd2, capture_output=True, text=True,
                        encoding="utf-8", errors="replace", timeout=600)
    try:
        tmp.unlink()
    except OSError:
        pass
    if p2.returncode != 0:
        print(f"[REMUX-FAIL] {src}: {p2.stderr[-300:]}", flush=True)
        return False
    return True


def run_enc(src: Path, dst: Path, mode_args: list[str], tag: str,
            log_dir: Path) -> dict:
    if dst.is_file() and dst.stat().st_size > 0:
        r = analyze.probe(dst)
        return {"ok": True, "skipped": True, "fps": None, "sec": None,
                "kbps": round(r["video_bps"] / 1000.0, 3)}
    log_dir.mkdir(parents=True, exist_ok=True)
    logs = []
    for reader in ("--avhw", "--avsw"):
        cmd = [str(QSV), "-i", str(src)]
        args = list(BASE_QSV)
        if reader == "--avsw":
            args = ["--avsw" if x == "--avhw" else x for x in args]
        cmd += args + mode_args + ["-f", "mov", "-o", str(dst)]
        log = log_dir / f"{tag}.{reader.lstrip('-')}.log"
        t0 = time.perf_counter()
        try:
            p = subprocess.run(cmd, capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=1800)
        except subprocess.TimeoutExpired:
            p = None
        sec = time.perf_counter() - t0
        text = (getattr(p, "stdout", "") or "") + "\n" + (getattr(p, "stderr", "") or "") if p else "timeout"
        log.write_text(text, encoding="utf-8", errors="replace")
        if p is not None and p.returncode == 0 and dst.is_file() and dst.stat().st_size > 0:
            m = re.search(r"encoded\s+\d+\s+frames,\s*([\d.]+)\s+fps", text)
            fps = float(m.group(1)) if m else None
            r = analyze.probe(dst)
            return {"ok": True, "skipped": False, "fps": fps, "sec": round(sec, 3),
                    "kbps": round(r["video_bps"] / 1000.0, 3),
                    "reader": reader.lstrip("-")}
        logs.append(f"{reader}: {text.strip().splitlines()[-3:]}")
    return {"ok": False, "error": " | ".join(logs)[-800:]}


def load_done(csv_path: Path) -> set[tuple[str, str, str, float]]:
    done = set()
    if not csv_path.is_file():
        return done
    with csv_path.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            try:
                done.add((row.get("clip", ""), row.get("mode", ""),
                          row.get("param", ""), float(row.get("target_kbps", 0) or 0)))
            except ValueError:
                pass
    return done


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--skip-metrics", action="store_true")
    args = ap.parse_args()

    RUN.mkdir(parents=True, exist_ok=True)
    (RUN / "logs").mkdir(exist_ok=True)
    (RUN / "clips").mkdir(exist_ok=True)
    (RUN / "outputs").mkdir(exist_ok=True)
    (RUN / "quality").mkdir(exist_ok=True)
    results_csv = RUN / "results.csv"
    fields = ["category", "clip", "source", "mode", "param", "target_kbps",
              "actual_kbps", "encode_fps", "encode_sec", "vmaf_mean", "vmaf_min",
              "vmaf_p1", "psnr", "ssim", "reader", "seconds", "output"]
    done = load_done(results_csv)
    new_file = not results_csv.is_file()
    fh = results_csv.open("a", encoding="utf-8", newline="")
    w = csv.DictWriter(fh, fieldnames=fields)
    if new_file:
        w.writeheader()

    samples = discover(args.limit)
    print(f"[PLAN] {len(samples)} clip(s)", flush=True)
    for i, s in enumerate(samples, 1):
        clip_dir = RUN / "clips" / f"{i:02d}_{s.category}"
        clip = clip_dir / "source.mp4"
        print(f"\n[{i}/{len(samples)}] {s.category} | {s.source}", flush=True)
        if not make_clip(s.source, clip):
            continue
        outdir = RUN / "outputs" / f"{i:02d}_{s.category}"
        logdir = RUN / "logs" / f"{i:02d}_{s.category}"
        outdir.mkdir(parents=True, exist_ok=True)
        icq_rows = []
        for q in ICQ_GRID:
            tag = f"icq{q}"
            dst = outdir / f"{tag}.mov"
            print(f"  ICQ {q} ...", end="", flush=True)
            r = run_enc(clip, dst, ["--icq", str(q)], tag, logdir)
            print(f" {r.get('kbps', '')} kbps fps={r.get('fps', '')} ok={r['ok']}", flush=True)
            if not r["ok"]:
                continue
            row = {"category": s.category, "clip": clip.name, "source": str(s.source),
                   "mode": "icq", "param": str(q), "target_kbps": "",
                   "actual_kbps": r["kbps"], "encode_fps": r["fps"],
                   "encode_sec": r["sec"], "reader": r.get("reader", ""),
                   "seconds": "", "output": str(dst)}
            if not args.skip_metrics:
                res = analyze.metric_one(output=dst, source=clip, scale="1280",
                                         log_dir=RUN / "quality" / f"{i:02d}_{s.category}",
                                         n_threads=4)
                row.update(vmaf_mean=res.get("vmaf_mean"), vmaf_min=res.get("vmaf_min"),
                           vmaf_p1=res.get("vmaf_p1"), psnr=res.get("psnr"),
                           ssim=res.get("ssim"), seconds=res.get("output_duration"))
            w.writerow(row)
            fh.flush()
            icq_rows.append((q, float(r["kbps"])))

        for q, actual in icq_rows:
            for mult in QVBR_MULT:
                target = int(round(actual * mult))
                key = (clip.name, "qvbr", str(target), float(target))
                tag = f"qvbr_{target}_q{QVBR_QUALITY}"
                dst = outdir / f"{tag}.mov"
                print(f"  QVBR target={target} (icq{q}={actual:.0f}) ...", end="", flush=True)
                r = run_enc(clip, dst, ["--qvbr", str(target),
                                        "--qvbr-quality", str(QVBR_QUALITY)],
                            tag, logdir)
                print(f" {r.get('kbps', '')} kbps fps={r.get('fps', '')} ok={r['ok']}", flush=True)
                if not r["ok"]:
                    continue
                row = {"category": s.category, "clip": clip.name, "source": str(s.source),
                       "mode": "qvbr", "param": str(target), "target_kbps": target,
                       "actual_kbps": r["kbps"], "encode_fps": r["fps"],
                       "encode_sec": r["sec"], "reader": r.get("reader", ""),
                       "seconds": "", "output": str(dst)}
                if not args.skip_metrics:
                    res = analyze.metric_one(output=dst, source=clip, scale="1280",
                                             log_dir=RUN / "quality" / f"{i:02d}_{s.category}",
                                             n_threads=4)
                    row.update(vmaf_mean=res.get("vmaf_mean"), vmaf_min=res.get("vmaf_min"),
                               vmaf_p1=res.get("vmaf_p1"), psnr=res.get("psnr"),
                               ssim=res.get("ssim"), seconds=res.get("output_duration"))
                w.writerow(row)
                fh.flush()
    fh.close()
    print(f"\n[DONE] {results_csv}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
