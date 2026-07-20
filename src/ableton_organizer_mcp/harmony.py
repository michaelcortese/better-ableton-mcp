"""Small deterministic music-theory engine for context-aware MIDI generation."""

from __future__ import annotations

import random
from collections import Counter
from typing import Any

NOTE_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
SCALES = {"major": (0, 2, 4, 5, 7, 9, 11), "minor": (0, 2, 3, 5, 7, 8, 10)}


def _flatten_notes(context: dict[str, Any]) -> list[dict[str, Any]]:
    notes: list[dict[str, Any]] = []
    for track in context.get("tracks", []):
        for clip in track.get("clips", []):
            notes.extend(note for note in clip.get("notes", []) if not note.get("mute", False))
    return notes


def infer_key(context: dict[str, Any]) -> dict[str, Any]:
    notes = _flatten_notes(context)
    if not notes:
        return {"root": 0, "mode": "minor", "name": "C minor", "confidence": 0.0, "pitch_classes": {}}

    histogram: Counter[int] = Counter()
    for note in notes:
        histogram[int(note["pitch"]) % 12] += max(0.125, float(note.get("duration", 0.25)))

    candidates = []
    total = sum(histogram.values()) or 1.0
    for root in range(12):
        for mode, intervals in SCALES.items():
            scale = {(root + interval) % 12 for interval in intervals}
            in_key = sum(weight for pc, weight in histogram.items() if pc in scale)
            tonic = histogram[root]
            dominant = histogram[(root + 7) % 12]
            score = in_key + tonic * 0.35 + dominant * 0.1
            candidates.append((score, root, mode, in_key / total))
    score, root, mode, coverage = max(candidates)
    del score
    return {
        "root": root,
        "mode": mode,
        "name": f"{NOTE_NAMES[root]} {mode}",
        "confidence": round(coverage, 3),
        "pitch_classes": {NOTE_NAMES[pc]: round(weight, 3) for pc, weight in sorted(histogram.items())},
    }


def _scale_pitches(root: int, mode: str, low: int, high: int) -> list[int]:
    allowed = {(root + interval) % 12 for interval in SCALES[mode]}
    return [pitch for pitch in range(low, high + 1) if pitch % 12 in allowed]


def generate_chords(key: dict[str, Any], bars: int, beats_per_bar: int = 4) -> list[dict[str, Any]]:
    root, mode = int(key["root"]), str(key["mode"])
    scale = SCALES[mode]
    degrees = (0, 5, 3, 4) if mode == "minor" else (0, 4, 5, 3)
    notes = []
    for bar in range(bars):
        degree = degrees[bar % len(degrees)]
        chord_degrees = (degree, (degree + 2) % 7, (degree + 4) % 7)
        chord_pitches = []
        for chord_degree in chord_degrees:
            octave_offset = 12 if chord_degree < degree else 0
            pitch_class_offset = scale[chord_degree] + octave_offset
            pitch = 48 + root + pitch_class_offset
            while pitch > 67:
                pitch -= 12
            chord_pitches.append(pitch)
        for pitch in sorted(chord_pitches):
            notes.append(
                {"pitch": pitch, "start_time": float(bar * beats_per_bar), "duration": float(beats_per_bar), "velocity": 76}
            )
    return notes


def generate_melody(
    key: dict[str, Any],
    bars: int,
    *,
    beats_per_bar: int = 4,
    density: float = 0.55,
    seed: int = 0,
) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    pitches = _scale_pitches(int(key["root"]), str(key["mode"]), 60, 84)
    weights_by_name = key.get("pitch_classes", {})
    weights = [1.0 + float(weights_by_name.get(NOTE_NAMES[pitch % 12], 0.0)) for pitch in pitches]
    step = 0.5
    total_steps = int(bars * beats_per_bar / step)
    previous = min(pitches, key=lambda pitch: abs(pitch - 72))
    notes = []
    for index in range(total_steps):
        strong_beat = index % int(1.0 / step) == 0
        chance = min(0.95, density + (0.15 if strong_beat else -0.1))
        if rng.random() > chance:
            continue
        local_weights = [weight / (1.0 + abs(pitch - previous) * 0.22) for pitch, weight in zip(pitches, weights)]
        pitch = rng.choices(pitches, weights=local_weights, k=1)[0]
        duration = 0.5 if rng.random() < 0.82 else 1.0
        notes.append(
            {"pitch": pitch, "start_time": round(index * step, 4), "duration": duration, "velocity": 92 if strong_beat else 78}
        )
        previous = pitch
    return notes


def generate_accompaniment(
    context: dict[str, Any],
    kind: str,
    bars: int,
    *,
    density: float = 0.55,
    seed: int = 0,
) -> dict[str, Any]:
    key = infer_key(context)
    if kind == "chords":
        notes = generate_chords(key, bars)
    elif kind == "melody":
        notes = generate_melody(key, bars, density=density, seed=seed)
    else:
        raise ValueError("kind must be 'melody' or 'chords'")
    return {"key": key, "kind": kind, "bars": bars, "notes": notes}

