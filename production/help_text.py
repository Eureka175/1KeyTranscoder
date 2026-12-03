"""English help text and section layout for the 1KeyTranscoder CLI.

The parser in :mod:`production.cli` defines the option *contract*; this module
only describes it to the operator.  Two views are provided:

* ``1kt.py --help``      — common options plus copy-paste examples;
* ``1kt.py --help-all``  — the complete reference, grouped by workflow.

Keeping the text here instead of inline in ``parse_args`` means the two views
cannot drift apart: both are rendered from the same action objects, and every
option is guaranteed to appear in the full reference.
"""

from __future__ import annotations

import argparse

SHORT_HELP = """\
1KeyTranscoder — recursive, resumable archive encoder / remuxer / repair tool.

Usage
  python 1kt.py --input DIR --output DIR [options]                 encode (default)
  python 1kt.py --input DIR --output DIR --remux --channel-sync    lossless remux
  python 1kt.py --input DIR --output DIR --repair ...              archive repair

Common options
  --input, --output             Input tree and output tree (required).
  --preset                      uhq | hq | small | smaller | fast  (default: hq)
  --encoder                     x265 | svtav1 | nvenc | qsv | nvenc-av1 | qsv-av1
                                (default: encoder declared by config/nvenc.json)
  --output-depth                8 | 10 | 12                       (default: 10)
  --output-chroma               420 | 422 | 444                (default: follow source)
  --resize WxH | --scale FACTOR resize; mutually exclusive
  --resize-algo                 bilinear | bicubic | lanczos     (default: lanczos)
  --check                       basic | advanced | full           (default: basic)
  --jobs                        1 | N | auto                     (default: auto)
  --channel-sync                fixed-delay multi-channel PCM alignment
  --channel-sync-groups         grouped-anchor detection (implies --channel-sync)
  --channel-sync-accurate       accurate small-offset mode (implies --channel-sync)
  --channel-sync-tv             windowed time-varying alignment (opt-in)
  --channel-sync-tv-policy      {hold,no_correction_gap,explicit_state,linear,next}
  --channel-sync-tv-coordinate  {latest-start,nearest-centre}
  --remux                       rebuild the container without re-encoding video
  --no-metadata                 strip camera metadata/data tracks (Sony/DJI)
  --preserve-metadata           keep Sony camera metadata (preservation path)
  --dji-join                    losslessly join DJI split segments first
  --headless                    no dashboard window (JSON status still written)
  --keep-work                   keep per-file work directories
  --dry-run                     plan only; do not encode
  --log-level                   error | warn | info | debug        (default: info)

Examples
  python 1kt.py --input IN --output OUT
  python 1kt.py --input IN --output OUT --preset small --encoder nvenc --output-chroma 420
  python 1kt.py --input IN --output OUT --remux --channel-sync
  python 1kt.py --input IN --output OUT --remux --dji-join --channel-sync --jobs 2
  python 1kt.py --input IN --output OUT --remux --channel-sync --no-metadata
  python 1kt.py --input IN --output OUT --encoder x265 --preset fast --dry-run
  python 1kt.py --input IN --output OUT --repair --repair-dirs ".*" --repair-json failed_files.json

Run "python 1kt.py --help-all" for every option and its defaults.
"""

FULL_EPILOG = """\
Examples
  Encode a tree with the default backend:
    python 1kt.py --input IN --output OUT
  Force NVENC and 4:2:0 10-bit output:
    python 1kt.py --input IN --output OUT --encoder nvenc --output-chroma 420
  Lossless remux plus channel alignment:
    python 1kt.py --input IN --output OUT --remux --channel-sync
  DJI split segments: join first, then remux/align:
    python 1kt.py --input IN --output OUT --remux --dji-join --channel-sync --jobs 2
  Remux while stripping camera metadata:
    python 1kt.py --input IN --output OUT --remux --channel-sync --no-metadata
  Repair an archive from its failed-files report:
    python 1kt.py --input IN --output OUT --repair --repair-json failed_files.json

Help
  -h, --help       common options and examples
  --help-all       this complete reference

See README.md, README.zh-CN.md and docs/ for detailed design notes.
"""

SECTION_ORDER: list[tuple[str, str]] = [
    ("Core", "Input/output and encoder selection."),
    ("Output format and scaling", "Chroma, bit depth, resolution and scaling."),
    ("Audio alignment", "Channel-sync modes and GPU alignment."),
    ("Metadata and container", "Remux and camera metadata policy."),
    ("DJI handling", "Split-segment joining for DJI recordings."),
    ("Scheduling, validation and logging", "Jobs, checks, async work and logs."),
    ("Repair mode", "Repair an existing archive from failure reports."),
    ("Paths and tools", "Explicit tool locations (normally auto-detected)."),
    ("Help", "Help and version."),
]

SECTION_BY_OPTION: dict[str, str] = {
    "--input": "Core",
    "--output": "Core",
    "--preset": "Core",
    "--encoder": "Core",
    "--config": "Core",
    "--output-depth": "Output format and scaling",
    "--output-chroma": "Output format and scaling",
    "--scaling-config": "Output format and scaling",
    "--resize": "Output format and scaling",
    "--scale": "Output format and scaling",
    "--resize-algo": "Output format and scaling",
    "--channel-sync": "Audio alignment",
    "--channel-sync-tv": "Audio alignment",
    "--channel-sync-tv-policy": "Audio alignment",
    "--channel-sync-tv-coordinate": "Audio alignment",
    "--channel-sync-accurate": "Audio alignment",
    "--channel-sync-groups": "Audio alignment",
    "--channel-sync-group-threshold": "Audio alignment",
    "--audio-plan": "Audio alignment",
    "--gpu-align": "Audio alignment",
    "--remux": "Metadata and container",
    "--no-metadata": "Metadata and container",
    "--preserve-metadata": "Metadata and container",
    "--dji-join": "DJI handling",
    "--dji-join-keep-temp": "DJI handling",
    "--check": "Scheduling, validation and logging",
    "--jobs": "Scheduling, validation and logging",
    "--experimental-multihw": "Scheduling, validation and logging",
    "--async-pipeline": "Scheduling, validation and logging",
    "--async-integrity": "Scheduling, validation and logging",
    "--no-async-integrity": "Scheduling, validation and logging",
    "--log-level": "Scheduling, validation and logging",
    "--verbose": "Scheduling, validation and logging",
    "--fresh-log": "Scheduling, validation and logging",
    "--headless": "Scheduling, validation and logging",
    "--retry-list": "Scheduling, validation and logging",
    "--keep-work": "Scheduling, validation and logging",
    "--no-downgrade": "Scheduling, validation and logging",
    "--dry-run": "Scheduling, validation and logging",
    "--repair": "Repair mode",
    "--repair-dirs": "Repair mode",
    "--repair-json": "Repair mode",
    "--repair-scratch": "Repair mode",
    "--repair-resume": "Repair mode",
    "--repair-retry-failed": "Repair mode",
    "--repair-limit": "Repair mode",
    "--repair-fix-layout": "Repair mode",
    "--repair-no-container-fix": "Repair mode",
    "--repair-no-groups": "Repair mode",
    "--repair-accurate": "Repair mode",
    "--repair-opt": "Repair mode",
    "--tool-nvencc": "Paths and tools",
    "--tool-qsvencc": "Paths and tools",
    "--ffmpeg": "Paths and tools",
    "--ffprobe": "Paths and tools",
    "--gpac-dir": "Paths and tools",
    "--gyroflow": "Paths and tools",
    "-h": "Help",
    "--help": "Help",
    "--help-all": "Help",
    "--version": "Help",
}

HELP_BY_OPTION: dict[str, str] = {
    "-h": "Show common options and examples.",
    "--help": "Show common options and examples.",
    "--help-all": "Show the complete option reference.",
    "--version": "Print version information and exit.",
    "--input": "Input root directory. Required.",
    "--output": "Output root directory. Required.",
    "--preset": "Quality preset (case-insensitive): UHQ, HQ, SMALL, SMALLER, FAST. Default: HQ.",
    "--encoder": (
        "Encoder backend. Default: the encoder declared by the config file "
        "(config/nvenc.json when --config is omitted). Hardware backends never "
        "fall back to software encoding. AV1 backends keep Sony rtmd/nrtm/uuid "
        "metadata but do not write an XAVC brand (AV1 is not part of XAVC) and "
        "output 4:2:0; 4:2:2 sources are downsampled with a warning."
    ),
    "--output-depth": (
        "Output bit depth override: 8, 10 or 12. Default: 10-bit for every "
        "output regardless of source depth. An unsupported explicit value is "
        "reported as an error rather than silently changed."
    ),
    "--output-chroma": (
        "Output chroma override: 420, 422 or 444. Default: follow the source "
        "chroma; capability-driven downgrade to 4:2:0 is reported. Mono "
        "input/output is not supported."
    ),
    "--config": "Path to the encoder profile JSON (default: config/nvenc.json).",
    "--scaling-config": (
        "Path to the scaling-rules JSON used by x265/SVT-AV1 (default: "
        "config/x265_scaling.json)."
    ),
    "--resize": (
        "Exact output resolution WxH (even dimensions; aspect ratio is not "
        "corrected). Mutually exclusive with --scale. Supported by all backends."
    ),
    "--scale": (
        "Scale the long edge by FACTOR while keeping the aspect ratio, e.g. "
        "0.5, 2 or 0.25. Mutually exclusive with --resize."
    ),
    "--resize-algo": "Scaling algorithm: bilinear, bicubic or lanczos (default: lanczos).",
    "--tool-nvencc": "Explicit NVEncC64.exe path; normally auto-detected under tools/.",
    "--tool-qsvencc": "Explicit QSVEncC64.exe path; normally auto-detected under tools/.",
    "--ffmpeg": "Explicit ffmpeg.exe path; normally auto-detected under tools/ or PATH.",
    "--ffprobe": "Explicit ffprobe.exe path; normally auto-detected under tools/ or PATH.",
    "--gpac-dir": "GPAC installation directory (contains MP4Box).",
    "--gyroflow": "Explicit Gyroflow.exe path for consumer-side metadata validation.",
    "--channel-sync": (
        "Fixed-delay alignment for multi-stream mono PCM layouts (typically "
        "CH1/CH2 wireless + CH3/CH4 wired at 48/96 kHz). Measures each channel "
        "against an anchor and applies an integer sample shift (tail-padded to "
        "keep full length). Empty/low-confidence/non-constant tracks are left "
        "untouched; healthy tracks are still corrected. With --remux the "
        "aligned audio is used when the container is rebuilt. Requires "
        "numpy/scipy for measurement."
    ),
    "--channel-sync-tv": (
        "EXPERIMENTAL, opt-in: windowed time-varying delay correction for "
        "recordings with real drift. Uses the frozen P3/P4 planning geometry "
        "(30 s window, 10 s hop) and applies per-window shifts. Default: off."
    ),
    "--channel-sync-tv-policy": (
        "Time-varying gap policy: hold, no_correction_gap, explicit_state, "
        "linear or next. Default: hold."
    ),
    "--channel-sync-tv-coordinate": (
        "Time-varying window coordinate: latest-start (default) or nearest-centre."
    ),
    "--channel-sync-accurate": (
        "Accurate small-offset mode: accepts offsets at 1, then 2, then 5 "
        "samples; falls back with a warning when a smaller step is not "
        "independently verified. Implies --channel-sync."
    ),
    "--channel-sync-groups": (
        "Detect grouped anchors (two unrelated microphone groups in one clip). "
        "Implies --channel-sync; a normal single-group clip is unchanged."
    ),
    "--channel-sync-group-threshold": (
        "Correlation threshold for grouped-anchor detection (default: internal "
        "production value)."
    ),
    "--audio-plan": (
        "Path to an explicit audio plan JSON. Mutually exclusive with "
        "--channel-sync and not supported with --remux."
    ),
    "--gpu-align": "GPU audio-alignment precision: off, fp32 (default) or fp64.",
    "--remux": (
        "Lossless container rebuild: copy all native tracks, no video encode. "
        "Sony XAVC, DJI (auto-detected) and, with --channel-sync, generic "
        "MP4/MOV are supported. Always rebuilds the container, even when audio "
        "is already aligned."
    ),
    "--no-metadata": (
        "Strip camera metadata/data tracks (Sony rtmd/nrtm/uuid/tref and DJI "
        "djmd/dbgi/tmcd). Generic MP4/MOV ignore this flag. With --no-metadata "
        "hardware decode is preferred for Sony sources; the known hardware "
        "leading-frame loss (HEVC 3 / AVC 2) is warned but accepted for speed."
    ),
    "--preserve-metadata": (
        "Explicitly request the Sony metadata-preservation path for supported "
        "sources (rtmd/nrtm/uuid). Cannot be combined with --no-metadata."
    ),
    "--dji-join": (
        "Join DJI split segments losslessly (progressive staging) before the "
        "normal encode/remux step."
    ),
    "--dji-join-keep-temp": "Keep DJI staging trees after completion for inspection.",
    "--check": (
        "Validation level: basic (container/streams), advanced (adds Gyroflow "
        "consumer checks where applicable) or full (adds PSNR/SSIM sampling "
        "for short clips). Default: basic."
    ),
    "--jobs": (
        "Hardware concurrency: 1, N or auto (adaptive). --jobs controls encoder "
        "slots, not total workers; verification uses its own single slot. The "
        "software path remains sequential."
    ),
    "--experimental-multihw": (
        "EXPERIMENTAL: run NVENC and QSV pools in parallel with one global "
        "concurrency budget."
    ),
    "--async-pipeline": (
        "Overlap audio channel-sync measurement with video encode (one global "
        "audio stage at a time)."
    ),
    "--async-integrity": (
        "Verify hardware-decode output on a separate verifier thread while the "
        "next file encodes (default: on)."
    ),
    "--no-async-integrity": "Disable asynchronous integrity verification.",
    "--log-level": "Log verbosity: error, warn, info (default) or debug.",
    "--verbose": "Shortcut for --log-level debug.",
    "--fresh-log": "Truncate existing run logs instead of appending.",
    "--headless": (
        "Do not open the dashboard console. dashboard.json is still written "
        "for unattended monitoring."
    ),
    "--retry-list": (
        "JSON list of previously failed files to retry (usually "
        "logs/failed_files.json)."
    ),
    "--keep-work": "Keep per-file work directories (reports are always copied to logs).",
    "--no-downgrade": (
        "Fail instead of automatically downgrading the encode format when the "
        "requested chroma/bit depth is unsupported."
    ),
    "--dry-run": "Plan and validate arguments only; do not encode or write media.",
    "--repair": (
        "Archive-repair mode: operate on already-delivered files without "
        "re-encoding video; controlled by the --repair-* options below."
    ),
    "--repair-dirs": "Regex selecting archive directories to repair (default: all).",
    "--repair-json": "Failure/report JSON describing which files to repair.",
    "--repair-scratch": "Scratch directory for repair mode (default: output/work).",
    "--repair-resume": "Resume a previous repair run, skipping completed files.",
    "--repair-retry-failed": "Retry count for failed repairs (default: 1).",
    "--repair-limit": "Maximum number of files to repair (0 = no limit).",
    "--repair-fix-layout": "Repair container layout in addition to audio/metadata.",
    "--repair-no-container-fix": "Disable container-level repair.",
    "--repair-no-groups": "Disable grouped-anchor detection during repair.",
    "--repair-accurate": "Enable accurate small-offset mode during repair.",
    "--repair-opt": (
        "Channel-sync option override for repair, K=V; may be repeated "
        "(e.g. --repair-opt verify_max_rel=0.2)."
    ),
}


class ShortHelpAction(argparse.Action):
    """Print the common-options view and exit."""

    def __init__(self, option_strings, dest=argparse.SUPPRESS,
                 default=argparse.SUPPRESS, help=None):
        super().__init__(option_strings=option_strings, dest=dest,
                         default=default, nargs=0, help=help)

    def __call__(self, parser, namespace, values, option_string=None):
        print(SHORT_HELP)
        parser.exit()


class FullHelpAction(argparse.Action):
    """Print the complete, grouped reference and exit."""

    def __init__(self, option_strings, dest=argparse.SUPPRESS,
                 default=argparse.SUPPRESS, help=None):
        super().__init__(option_strings=option_strings, dest=dest,
                         default=default, nargs=0, help=help)

    def __call__(self, parser, namespace, values, option_string=None):
        print(parser.format_help())
        parser.exit()


def apply_english_help(parser: argparse.ArgumentParser) -> None:
    """Translate help text and regroup actions into workflow sections.

    Parsing is untouched: this only rewrites ``action.help`` and the action
    groups used by ``format_help()``.  Every action must remain reachable in
    the full reference; a missing section falls back to "Help".
    """
    actions = list(parser._actions)
    # Discard the default "positional arguments"/"options" groups; rebuild.
    parser._action_groups = []
    groups: dict[str, argparse._ArgumentGroup] = {}
    for title, description in SECTION_ORDER:
        groups[title] = parser.add_argument_group(title, description)

    for action in actions:
        section = "Help"
        for option in action.option_strings:
            if option in SECTION_BY_OPTION:
                section = SECTION_BY_OPTION[option]
                break
        for option in action.option_strings:
            if option in HELP_BY_OPTION:
                action.help = HELP_BY_OPTION[option]
                break
        if not action.option_strings and action.dest in (
                "input", "output", "preset", "encoder"):
            section = "Core"
        groups.setdefault(section, groups["Help"])._group_actions.append(action)
