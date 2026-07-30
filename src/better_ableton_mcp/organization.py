"""Deterministic classification and naming for Ableton Live sets."""

from __future__ import annotations

import re
from collections import Counter
from typing import Any


CATEGORIES = {
    "drums": {"rank": 10, "prefix": "DRM", "color": 0xE2675A},
    "bass": {"rank": 20, "prefix": "BAS", "color": 0x8B5CF6},
    "music": {"rank": 30, "prefix": "MUS", "color": 0x4F8DD6},
    "vocals": {"rank": 40, "prefix": "VOX", "color": 0xE88AC4},
    "fx": {"rank": 50, "prefix": "FX", "color": 0x38B2AC},
    "reference": {"rank": 60, "prefix": "REF", "color": 0xA0AEC0},
    "utility": {"rank": 70, "prefix": "AUX", "color": 0xD6A84F},
}

KEYWORDS = {
    "drums": (
        "kick", "snare", "clap", "hat", "hihat", "drum", "perc", "tom",
        "cymbal", "ride", "crash", "shaker", "rim", "breakbeat",
    ),
    "bass": ("bass", "sub", "low end", "lowend", "808"),
    "vocals": ("vocal", "vox", "voice", "acapella", "choir", "spoken"),
    "fx": ("fx", "sfx", "riser", "impact", "sweep", "noise", "foley", "atmo"),
    "reference": ("reference", "ref", "master print", "rough mix", "premaster"),
    "music": (
        "lead", "pad", "chord", "keys", "piano", "synth", "guitar", "string",
        "pluck", "arp", "melody", "organ", "brass", "mallet",
    ),
}

_OLD_PREFIX = re.compile(r"^\s*(?:\d{2}\s*[-_.:]?\s*)?(?:DRM|BAS|MUS|VOX|FX|REF|AUX)\s*[-_.:]?\s*", re.I)
_GENERIC_TRACK = re.compile(r"^(?:midi|audio|track)(?:\s+\d+)?$", re.I)
_GENERIC_CLIP = re.compile(r"^(?:clip|midi|audio)?(?:\s*\d+)?$", re.I)


def clean_name(name: str) -> str:
    cleaned = _OLD_PREFIX.sub("", (name or "").strip())
    return re.sub(r"\s+", " ", cleaned).strip()


def classify_track(track: dict[str, Any]) -> str:
    device_names = " ".join(
        str(device.get("name", "")) + " " + str(device.get("class_name", ""))
        for device in track.get("devices", [])
    )
    haystack = " ".join(
        [str(track.get("name", "")), str(track.get("group_name", "")), device_names]
    ).lower()

    scores = Counter()
    for category, words in KEYWORDS.items():
        # Give equal weight to keywords regardless of source (name, group name, devices)
        for word in words:
            if word in haystack:
                scores[category] += 1
                # Bonus if the keyword appears in the track name itself (more specific signal)
                if word in str(track.get("name", "")).lower():
                    scores[category] += 1

    # Drum Rack is stronger evidence than a vague track name such as "MIDI 1".
    if "drumrack" in haystack or "drum rack" in haystack:
        scores["drums"] += 5
    # Explicit vocal terminology should beat role words such as "lead" or "pad".
    if any(word in str(track.get("name", "")).lower() for word in KEYWORDS["vocals"]):
        scores["vocals"] += 2
    if track.get("is_group"):
        # Group names are usually already semantic; classify from the name only.
        scores = Counter({category: sum(word in str(track.get("name", "")).lower() for word in words) for category, words in KEYWORDS.items()})

    if scores and max(scores.values()) > 0:
        return min(scores, key=lambda category: (-scores[category], CATEGORIES[category]["rank"]))
    return "music" if track.get("is_midi_track") else "utility"


def build_sort_plan(
    tracks: list[dict[str, Any]],
    *,
    rename_tracks: bool = True,
    recolor_tracks: bool = True,
    normalize_clips: bool = True,
) -> dict[str, Any]:
    """Create an idempotent plan. The Remote Script applies it as one undo step."""
    classified = [(track, classify_track(track)) for track in tracks]
    counts: Counter[str] = Counter()
    operations = []

    for track, category in classified:
        counts[category] += 1
        settings = CATEGORIES[category]
        base = clean_name(str(track.get("name", "")))
        if not base or _GENERIC_TRACK.match(base):
            devices = track.get("devices", [])
            base = clean_name(str(devices[0].get("name", ""))) if devices else "Track"
        new_name = f"{settings['rank']:02d} {settings['prefix']} - {base}"

        clip_operations = []
        if normalize_clips:
            for clip in track.get("session_clips", []):
                old_clip_name = str(clip.get("name", "")).strip()
                if not old_clip_name or _GENERIC_CLIP.match(old_clip_name):
                    clip_name = f"{base} - Scene {int(clip['index']) + 1:02d}"
                else:
                    clip_name = old_clip_name
                clip_operations.append(
                    {"view": "session", "index": int(clip["index"]), "name": clip_name, "color": settings["color"]}
                )
            for clip in track.get("arrangement_clips", []):
                old_clip_name = str(clip.get("name", "")).strip()
                clip_name = old_clip_name or f"{base} - Arrangement {int(clip['index']) + 1:02d}"
                clip_operations.append(
                    {"view": "arrangement", "index": int(clip["index"]), "name": clip_name, "color": settings["color"]}
                )

        operations.append(
            {
                "track_index": int(track["index"]),
                "old_name": track.get("name", ""),
                "name": new_name if rename_tracks else track.get("name", ""),
                "color": settings["color"] if recolor_tracks else track.get("color", settings["color"]),
                "category": category,
                "clips": clip_operations,
            }
        )

    return {
        "operations": operations,
        "summary": dict(counts),
    }
