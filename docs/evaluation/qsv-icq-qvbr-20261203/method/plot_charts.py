#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Charts for the QSV HEVC ICQ vs QVBR comparison."""
from __future__ import annotations

import csv
import json
import statistics
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parent
CSV = ROOT / "run" / "results.csv"
OUT = ROOT / "charts"
OUT.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 10,
    "axes.titlesize": 11,
    "axes.titleweight": "bold",
    "axes.labelsize": 10,
    "figure.dpi": 180,
    "savefig.dpi": 220,
    "savefig.bbox": "tight",
    "axes.spines.top": False,
    "axes.spines.right": False,
})

CAT = {
    "dji_night": "DJI night",
    "dji_day": "DJI day",
    "dji_mixed": "DJI mixed",
    "rec709_fixed": "Fixed cam",
    "rec709_handheld": "Handheld",
    "rec709_event": "Event low-light",
    "night_highiso": "Night high ISO",
}
COLORS = {
    "dji_night": "#1f4e79",
    "dji_day": "#2e75b6",
    "dji_mixed": "#5b9bd5",
    "rec709_fixed": "#c55a11",
    "rec709_handheld": "#ed7d31",
    "rec709_event": "#a5a5a5",
    "night_highiso": "#7030a0",
}


def load():
    rows = list(csv.DictReader(CSV.open(encoding="utf-8")))
    clips = {}
    for r in rows:
        if not r.get("vmaf_mean"):
            continue
        key = (r["category"], r["source"], r["clip"])
        point = {
            "kbps": float(r["actual_kbps"]),
            "vmaf": float(r["vmaf_mean"]),
            "psnr": float(r["psnr"]) if r.get("psnr") else None,
            "ssim": float(r["ssim"]) if r.get("ssim") else None,
            "fps": float(r["encode_fps"]) if r.get("encode_fps") else None,
            "param": r["param"],
            "target": float(r["target_kbps"]) if r.get("target_kbps") else None,
        }
        clips.setdefault(key, {"icq": [], "qvbr": []})
        clips[key][r["mode"]].append(point)
    for d in clips.values():
        for mode in ("icq", "qvbr"):
            d[mode].sort(key=lambda p: p["kbps"])
    return rows, clips


def matched(clips):
    out = []
    for (cat, source, _clip), d in clips.items():
        icq, qv = d["icq"], d["qvbr"]
        for p in icq:
            bracket = None
            for a, b in zip(qv, qv[1:]):
                if min(a["kbps"], b["kbps"]) <= p["kbps"] <= max(a["kbps"], b["kbps"]):
                    bracket = (a, b)
                    break
            if bracket is None:
                near = min(qv, key=lambda x: abs(x["kbps"] - p["kbps"])) if qv else None
                if near and abs(near["kbps"] - p["kbps"]) / max(1.0, p["kbps"]) <= 0.03:
                    bracket = (near, near)
            if bracket is None:
                continue
            a, b = bracket
            if b["kbps"] == a["kbps"]:
                vmaf = (a["vmaf"] + b["vmaf"]) / 2.0
            else:
                vmaf = a["vmaf"] + (p["kbps"] - a["kbps"]) * (
                    b["vmaf"] - a["vmaf"]) / (b["kbps"] - a["kbps"])
            out.append({"category": cat, "source": source, "icq_q": int(p["param"]),
                        "kbps": p["kbps"], "icq_vmaf": p["vmaf"],
                        "qvbr_vmaf": vmaf, "delta": vmaf - p["vmaf"]})
    return out


def fig_rate_quality(clips):
    cats = [c for c in CAT if any(k[0] == c for k in clips)]
    fig, axes = plt.subplots(2, 4, figsize=(16, 8.2), sharex=False, sharey=False)
    axes = axes.reshape(-1)
    for ax, cat in zip(axes, cats):
        keys = [k for k in clips if k[0] == cat]
        key = keys[0]
        d = clips[key]
        icq, qv = d["icq"], d["qvbr"]
        ax.plot([p["kbps"] / 1000 for p in icq], [p["vmaf"] for p in icq],
                "o-", color="#1f4e79", lw=2, ms=5, label="ICQ")
        ax.plot([p["kbps"] / 1000 for p in qv], [p["vmaf"] for p in qv],
                "s--", color="#ed7d31", lw=1.8, ms=4, label="QVBR")
        for p in icq:
            ax.annotate(f'{p["param"]}', (p["kbps"] / 1000, p["vmaf"]),
                        textcoords="offset points", xytext=(0, 7),
                        ha="center", fontsize=7, color="#1f4e79")
        ax.set_title(CAT[cat])
        ax.set_xlabel("Video bitrate (Mbps)")
        ax.set_ylabel("VMAF (1280w)")
        ax.grid(alpha=0.25)
        ax.legend(frameon=False, fontsize=8, loc="lower right")
    for ax in axes[len(cats):]:
        ax.axis("off")
    fig.suptitle("QSV HEVC: ICQ vs QVBR rate-quality curves (one representative clip per category)",
                 fontsize=13, fontweight="bold", y=1.01)
    fig.tight_layout()
    fig.savefig(OUT / "01_rate_quality_curves.png")
    plt.close(fig)


def fig_matched_scatter(m):
    fig, ax = plt.subplots(figsize=(7.2, 6.4))
    for cat in CAT:
        pts = [x for x in m if x["category"] == cat]
        if not pts:
            continue
        ax.scatter([p["icq_vmaf"] for p in pts], [p["qvbr_vmaf"] for p in pts],
                   s=46, color=COLORS[cat], alpha=0.85, edgecolor="white",
                   linewidth=0.5, label=f"{CAT[cat]} (n={len(pts)})")
    lo = min(min(p["icq_vmaf"], p["qvbr_vmaf"]) for p in m) - 0.4
    hi = max(max(p["icq_vmaf"], p["qvbr_vmaf"]) for p in m) + 0.4
    ax.plot([lo, hi], [lo, hi], "--", color="#777777", lw=1.2, label="QVBR = ICQ")
    ax.set_xlim(lo, hi)
    ax.set_ylim(lo, hi)
    ax.set_xlabel("ICQ VMAF at its own bitrate")
    ax.set_ylabel("QVBR interpolated VMAF at the same bitrate")
    ax.set_title("Same-bitrate VMAF: most points fall below the diagonal")
    ax.grid(alpha=0.25)
    ax.legend(frameon=False, fontsize=7.2, loc="lower right", ncol=2)
    mean_d = statistics.mean(p["delta"] for p in m)
    ax.text(0.03, 0.97, f"n={len(m)}   mean Δ={mean_d:+.3f} VMAF",
            transform=ax.transAxes, va="top", fontsize=9,
            bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="#cccccc"))
    fig.tight_layout()
    fig.savefig(OUT / "02_matched_scatter.png")
    plt.close(fig)


def fig_category_delta(m):
    cats = [c for c in CAT if any(p["category"] == c for p in m)]
    means, counts = [], []
    for cat in cats:
        vals = [p["delta"] for p in m if p["category"] == cat]
        counts.append(len(vals))
        means.append(statistics.mean(vals))
    order = np.argsort(means)
    cats = [cats[i] for i in order]
    means = [means[i] for i in order]
    counts = [counts[i] for i in order]
    fig, ax = plt.subplots(figsize=(8.2, 4.4))
    colors = ["#c00000" if v < 0 else "#2e7d32" for v in means]
    bars = ax.barh([CAT[c] for c in cats], means, color=colors, alpha=0.9,
                   edgecolor="white")
    ax.axvline(0, color="#333333", lw=1)
    for bar, v, n in zip(bars, means, counts):
        x = bar.get_width()
        ax.text(x + (0.006 if x >= 0 else -0.006), bar.get_y() + bar.get_height() / 2,
                f"{v:+.3f}  n={n}", va="center",
                ha="left" if x >= 0 else "right", fontsize=8.5)
    ax.set_xlabel("Mean VMAF difference (QVBR − ICQ) at matched bitrate")
    ax.set_title("ICQ better at matched bitrate in most content categories")
    ax.grid(axis="x", alpha=0.25)
    ax.margins(x=0.18)
    fig.tight_layout()
    fig.savefig(OUT / "03_category_delta.png")
    plt.close(fig)


def fig_qualitypoint_delta(m):
    qs = sorted({p["icq_q"] for p in m})
    means, counts = [], []
    for q in qs:
        vals = [p["delta"] for p in m if p["icq_q"] == q]
        means.append(statistics.mean(vals))
        counts.append(len(vals))
    fig, ax = plt.subplots(figsize=(6.6, 4.1))
    bars = ax.bar([str(q) for q in qs], means,
                  color=["#c00000" if v < 0 else "#2e7d32" for v in means],
                  edgecolor="white", width=0.55)
    ax.axhline(0, color="#333333", lw=1)
    for bar, v, n in zip(bars, means, counts):
        ax.text(bar.get_x() + bar.get_width() / 2,
                v + (0.006 if v >= 0 else -0.006),
                f"{v:+.3f}\nn={n}", ha="center",
                va="bottom" if v >= 0 else "top", fontsize=8.5)
    ax.set_xlabel("ICQ quality point")
    ax.set_ylabel("QVBR − ICQ VMAF")
    ax.set_title("ICQ's advantage grows at lower bitrate / higher ICQ value")
    ax.grid(axis="y", alpha=0.25)
    ax.margins(y=0.18)
    fig.tight_layout()
    fig.savefig(OUT / "04_qualitypoint_delta.png")
    plt.close(fig)


def fig_speed_target(rows, m):
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.3))
    icq_fps = [float(r["encode_fps"]) for r in rows
               if r["mode"] == "icq" and r.get("encode_fps")]
    qv_fps = [float(r["encode_fps"]) for r in rows
              if r["mode"] == "qvbr" and r.get("encode_fps")]
    bp = ax1.boxplot([icq_fps, qv_fps], patch_artist=True, widths=0.5,
                     medianprops=dict(color="#222222", lw=1.5))
    for patch, color in zip(bp["boxes"], ["#1f4e79", "#ed7d31"]):
        patch.set_facecolor(color)
        patch.set_alpha(0.75)
    ax1.set_xticks([1, 2])
    ax1.set_xticklabels([f"ICQ\n(n={len(icq_fps)})", f"QVBR\n(n={len(qv_fps)})"])
    ax1.set_ylabel("Encode speed (fps)")
    ax1.set_title("Encode speed is effectively identical")
    ax1.grid(axis="y", alpha=0.25)

    cats = [c for c in CAT if any(r["category"] == c and r["mode"] == "qvbr"
                                  and r.get("target_kbps") for r in rows)]
    ratios = [[float(r["actual_kbps"]) / float(r["target_kbps"]) for r in rows
               if r["category"] == cat and r["mode"] == "qvbr" and r.get("target_kbps")]
              for cat in cats]
    bp2 = ax2.boxplot(ratios, vert=False, patch_artist=True, widths=0.55,
                      medianprops=dict(color="#222222", lw=1.4))
    for patch, cat in zip(bp2["boxes"], cats):
        patch.set_facecolor(COLORS[cat])
        patch.set_alpha(0.75)
    ax2.axvline(1.0, color="#c00000", ls="--", lw=1.2, label="target = 1.0")
    ax2.set_yticks(range(1, len(cats) + 1))
    ax2.set_yticklabels([CAT[c] for c in cats], fontsize=8.5)
    ax2.set_xlabel("QVBR actual / target bitrate")
    ax2.set_title("QVBR undershoots its target, especially at high rates")
    ax2.legend(frameon=False, fontsize=8, loc="lower right")
    ax2.grid(axis="x", alpha=0.25)
    fig.tight_layout()
    fig.savefig(OUT / "05_speed_and_target.png")
    plt.close(fig)


def fig_delta_distribution(m):
    vals = [p["delta"] for p in m]
    fig, ax = plt.subplots(figsize=(7.2, 4.0))
    ax.hist(vals, bins=14, color="#5b9bd5", edgecolor="white", alpha=0.9)
    ax.axvline(0, color="#333333", lw=1.2)
    ax.axvline(statistics.mean(vals), color="#c00000", ls="--", lw=1.5,
               label=f"mean {statistics.mean(vals):+.3f}")
    ax.axvline(statistics.median(vals), color="#ed7d31", ls=":", lw=1.5,
               label=f"median {statistics.median(vals):+.3f}")
    ax.set_xlabel("QVBR − ICQ VMAF at matched bitrate")
    ax.set_ylabel("Matched ICQ points")
    ax.set_title("Distribution of same-bitrate VMAF differences")
    ax.legend(frameon=False, fontsize=8)
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(OUT / "06_delta_distribution.png")
    plt.close(fig)


def main():
    rows, clips = load()
    m = matched(clips)
    fig_rate_quality(clips)
    fig_matched_scatter(m)
    fig_category_delta(m)
    fig_qualitypoint_delta(m)
    fig_speed_target(rows, m)
    fig_delta_distribution(m)
    print(f"charts: {OUT}  files={len(list(OUT.glob('*.png')))}")


if __name__ == "__main__":
    main()
