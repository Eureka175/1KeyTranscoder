"""Explicit configuration loading and executable discovery.

Encoder/scaling profiles live in the repository's ``configs/`` directory
(``configs/x265.json``, ``configs/x265_scaling.json``, ...).  They are
resolved relative to the project root; an explicit ``--config`` path may be
absolute, relative to the project root, or relative to ``configs/``.

There is no "*.json anywhere" heuristic: a fixed default name is looked up
in exactly two places (project root for backward compatibility, then
``configs/``), so an unrelated JSON can never be auto-detected or modified.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

from .models import PRESETS, SOURCE_CLASSES


def resolve_config_file(
    script_dir: Path,
    explicit: str | None,
    default_name: str,
) -> Path:
    if explicit:
        p = Path(explicit)
        if not p.is_absolute():
            p = script_dir / p
            if not p.is_file():
                p = script_dir / "configs" / explicit
        if not p.is_file():
            raise FileNotFoundError(f"JSON config not found: {p}")
        return p.resolve()

    for p in (script_dir / default_name,
              script_dir / "configs" / default_name):
        if p.is_file():
            return p.resolve()
    raise FileNotFoundError(
        f"{default_name} not found beside the script or in configs/: "
        f"{script_dir / default_name}. "
        "Use an explicit option to specify it."
    )


def load_json_file(path: Path) -> dict[str, Any]:
    try:
        with path.open("r", encoding="utf-8-sig") as f:
            data = json.load(f)
    except json.JSONDecodeError as exc:
        raise ValueError(
            f"Invalid JSON: {path} | line {exc.lineno}, "
            f"column {exc.colno}: {exc.msg}"
        ) from exc

    if not isinstance(data, dict):
        raise ValueError(f"JSON root must be an object: {path}")

    return data


def load_config(path: Path) -> dict[str, Any]:
    """Load and validate the x265 base profile JSON (x265.json)."""
    data = load_json_file(path)

    profiles = data.get("profile")
    if not isinstance(profiles, dict):
        raise ValueError("JSON must contain an object named 'profile'.")

    missing = [preset for preset in PRESETS if preset not in profiles]
    if missing:
        raise ValueError(
            f"Missing profile(s): {', '.join(missing)}"
        )

    for preset in PRESETS:
        profile = profiles[preset]
        if not isinstance(profile, dict):
            raise ValueError(f"profile.{preset} must be an object.")

        required = ("preset", "crf", "rd", "vbv_maxrate", "vbv_bufsize")
        missing_fields = [key for key in required if key not in profile]
        if missing_fields:
            raise ValueError(
                f"profile.{preset} missing: {', '.join(missing_fields)}"
            )

        if "rdo" in profile:
            raise ValueError(
                f"profile.{preset} contains obsolete key 'rdo'; use 'rd'."
            )

    return data


def load_svtav1_config(path: Path) -> dict[str, Any]:
    """Load and validate the SVT-AV1 base profile JSON (svtav1.json)."""
    data = load_json_file(path)

    profiles = data.get("profile")
    if not isinstance(profiles, dict):
        raise ValueError("JSON must contain an object named 'profile'.")

    missing = [preset for preset in PRESETS if preset not in profiles]
    if missing:
        raise ValueError(
            f"Missing profile(s): {', '.join(missing)}"
        )

    for preset in PRESETS:
        profile = profiles[preset]
        if not isinstance(profile, dict):
            raise ValueError(f"profile.{preset} must be an object.")

        required = ("preset", "tune", "crf", "keyint", "lookahead",
                    "vbv_maxrate")
        missing_fields = [key for key in required if key not in profile]
        if missing_fields:
            raise ValueError(
                f"profile.{preset} missing: {', '.join(missing_fields)}"
            )

        svt_preset = profile["preset"]
        if not isinstance(svt_preset, int) or not -2 <= svt_preset <= 13:
            raise ValueError(
                f"profile.{preset}.preset must be an integer in -2..13 "
                f"(SVT-AV1 preset range)."
            )

    return data


def load_scaling_config(path: Path) -> dict[str, Any]:
    """Load and validate x265_scaling.json (source-dependent rules)."""
    data = load_json_file(path)

    reference = data.get("reference")
    if not isinstance(reference, dict):
        raise ValueError(
            f"{path.name} must contain an object named 'reference'."
        )
    for key in ("width", "height", "fps"):
        if key not in reference:
            raise ValueError(
                f"{path.name}: reference missing '{key}'."
            )

    param_rules = data.get("param_rules", {})
    if not isinstance(param_rules, dict):
        raise ValueError(f"{path.name}: 'param_rules' must be an object.")
    for name, rule in param_rules.items():
        if name.startswith("_"):
            continue
        if not isinstance(rule, dict):
            raise ValueError(
                f"{path.name}: param_rules.{name} must be an object."
            )
        mode = rule.get("mode", "fixed")
        if mode not in ("fixed", "fps", "sqrt_pixels", "pixel_rate"):
            raise ValueError(
                f"{path.name}: param_rules.{name} has unknown "
                f"mode '{mode}'."
            )

    classification = data.get("classification", {})
    if not isinstance(classification, dict):
        raise ValueError(
            f"{path.name}: 'classification' must be an object."
        )

    dynamic_vbv = data.get("dynamic_vbv", {})
    if not isinstance(dynamic_vbv, dict):
        raise ValueError(
            f"{path.name}: 'dynamic_vbv' must be an object."
        )
    for preset, per_class in dynamic_vbv.items():
        if preset.startswith("_"):
            continue
        if preset not in PRESETS:
            raise ValueError(
                f"{path.name}: dynamic_vbv.{preset} is not a known "
                f"profile ({', '.join(PRESETS)})."
            )
        if not isinstance(per_class, dict):
            raise ValueError(
                f"{path.name}: dynamic_vbv.{preset} must be an object."
            )
        for cls, rule in per_class.items():
            if cls not in SOURCE_CLASSES:
                raise ValueError(
                    f"{path.name}: dynamic_vbv.{preset}.{cls} is not a "
                    f"known source class ({', '.join(SOURCE_CLASSES)})."
                )
            for key in ("min_ratio", "target_ratio", "max_ratio"):
                if key not in rule:
                    raise ValueError(
                        f"{path.name}: dynamic_vbv.{preset}.{cls} "
                        f"missing '{key}'."
                    )
            if not (
                float(rule["min_ratio"])
                <= float(rule["target_ratio"])
                <= float(rule["max_ratio"])
            ):
                raise ValueError(
                    f"{path.name}: dynamic_vbv.{preset}.{cls} must "
                    f"satisfy min_ratio <= target_ratio <= max_ratio."
                )

    return data


def find_executable(
    name: str,
    script_dir: Path,
    explicit: str | None = None,
) -> Path:
    exe_name = name if name.lower().endswith(".exe") else f"{name}.exe"

    if explicit:
        p = Path(explicit)
        if not p.is_absolute():
            p = script_dir / p
        if not p.is_file():
            raise FileNotFoundError(f"{exe_name} not found: {p}")
        return p.resolve()

    candidates = [
        script_dir / exe_name,
        script_dir / "tools" / exe_name,
        Path.cwd() / exe_name,
        Path.cwd() / "tools" / exe_name,
    ]

    for candidate in candidates:
        if candidate.is_file():
            return candidate.resolve()

    found = shutil.which(exe_name)
    if found:
        return Path(found).resolve()

    raise FileNotFoundError(
        f"Could not find {exe_name}. "
        "Expected it beside the script, under tools\\, or in PATH."
    )


def find_hw_tool(
    script_dir: Path,
    exe_name: str,
    explicit: str | None = None,
) -> Path:
    """Locate a rigaya encoder executable (tools/<ToolVer>/<exe>.exe).

    Deliberately **excludes** ``tools/avhw/``.  That tree holds the
    hardware-decode research builds, which must be selected by
    ``encoders.hwdecode.resolve_decode_tool`` (the per-file ``--avhw``
    route) and never picked up by a directory glob: the two builds differ
    only in behaviour, so an accidental swap would be invisible until
    frames went missing.  Selection here is deterministic — the shipped
    build under ``tools/<ToolVer>`` — rather than dependent on sort order.
    """
    if explicit:
        p = Path(explicit)
        if not p.is_absolute():
            p = script_dir / p
        if not p.is_file():
            raise FileNotFoundError(f"{exe_name} not found: {p}")
        return p.resolve()

    candidates = [
        p for p in sorted((script_dir / "tools").glob(f"**/{exe_name}"))
        if "avhw" not in {part.lower() for part in p.parts}
    ]
    if candidates:
        return candidates[0].resolve()

    found = shutil.which(exe_name)
    if found:
        return Path(found).resolve()

    raise FileNotFoundError(
        f"Could not find {exe_name}. Expected under tools\\ "
        "(e.g. tools/NVEncC_9.31_x64/) or in PATH; use --tool-* to "
        "specify an explicit path."
    )


def verify_executable(path: Path, expected: str) -> None:
    try:
        result = subprocess.run(
            [str(path), "-version"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise RuntimeError(
            f"Cannot execute {expected}: {path} | {exc}"
        ) from exc

    text = (result.stdout or "") + (result.stderr or "")
    lower = text.lower()

    if result.returncode != 0:
        raise RuntimeError(
            f"{expected} returned {result.returncode}: {path}"
        )

    if expected.lower() == "ffmpeg" and "ffmpeg version" not in lower:
        raise RuntimeError(
            f"Path is not behaving like ffmpeg.exe: {path}"
        )

    if expected.lower() == "ffprobe" and "ffprobe version" not in lower:
        raise RuntimeError(
            f"Path is not behaving like ffprobe.exe: {path}"
        )
