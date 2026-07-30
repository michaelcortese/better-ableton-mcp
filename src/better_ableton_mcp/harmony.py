"""Small deterministic music-theory engine for context-aware MIDI generation."""

from __future__ import annotations

import math
import random
from collections import Counter
from collections.abc import Mapping, Sequence
from typing import Any

from .audio_analysis import AudioHarmonicAnalysis

NOTE_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
SCALES = {
    "major": (0, 2, 4, 5, 7, 9, 11),
    "minor": (0, 2, 3, 5, 7, 8, 10),
    "dorian": (0, 2, 3, 5, 7, 9, 10),
    "phrygian": (0, 1, 3, 5, 7, 8, 10),
    "lydian": (0, 2, 4, 6, 7, 9, 11),
    "mixolydian": (0, 2, 4, 5, 7, 9, 10),
    "locrian": (0, 1, 3, 5, 6, 8, 10),
}
CHORD_TEMPLATES: tuple[tuple[str, tuple[int, ...]], ...] = (
    ("", (0, 4, 7)),
    ("m", (0, 3, 7)),
    ("dim", (0, 3, 6)),
    ("aug", (0, 4, 8)),
    ("sus2", (0, 2, 7)),
    ("sus4", (0, 5, 7)),
    ("7", (0, 4, 7, 10)),
    ("maj7", (0, 4, 7, 11)),
    ("m7", (0, 3, 7, 10)),
    ("m7b5", (0, 3, 6, 10)),
    ("dim7", (0, 3, 6, 9)),
    ("mMaj7", (0, 3, 7, 11)),
    ("7sus4", (0, 5, 7, 10)),
    ("aug7", (0, 4, 8, 10)),
    ("6", (0, 4, 7, 9)),
    ("m6", (0, 3, 7, 9)),
    ("add9", (0, 2, 4, 7)),
    ("9", (0, 2, 4, 7, 10)),
    ("maj9", (0, 2, 4, 7, 11)),
    ("m9", (0, 2, 3, 7, 10)),
    ("7b9", (0, 1, 4, 7, 10)),
    ("7#9", (0, 3, 4, 7, 10)),
    ("7#5", (0, 4, 8, 10)),
    ("11", (0, 4, 5, 7, 10)),
    ("m11", (0, 3, 5, 7, 10)),
    ("13", (0, 4, 7, 9, 10)),
    ("maj13", (0, 4, 7, 9, 11)),
)


def _flatten_notes(context: dict[str, Any]) -> list[dict[str, Any]]:
    notes: list[dict[str, Any]] = []
    for track in context.get("tracks", []):
        for clip in track.get("clips", []):
            notes.extend(note for note in clip.get("notes", []) if not note.get("mute", False))
    return notes


def infer_key(context: dict[str, Any]) -> dict[str, Any]:
    notes = _flatten_notes(context)
    histogram: Counter[int] = Counter()
    for note in notes:
        histogram[int(note["pitch"]) % 12] += max(0.125, float(note.get("duration", 0.25)))

    return infer_key_from_pitch_class_weights(histogram)


def infer_key_from_pitch_class_weights(
    weights: Mapping[int, float] | Sequence[float],
) -> dict[str, Any]:
    """Infer a key from octave-independent harmonic evidence.

    Tests all 7 diatonic modes (major, minor, dorian, phrygian, lydian,
    mixolydian, locrian) and returns the best match.
    """
    if isinstance(weights, Mapping):
        histogram = Counter(
            {int(pitch_class) % 12: float(weight) for pitch_class, weight in weights.items()}
        )
    else:
        histogram = Counter(
            {pitch_class: float(weight) for pitch_class, weight in enumerate(weights) if weight > 0.0}
        )
    if not histogram or sum(histogram.values()) <= 0.0:
        return {"root": 0, "mode": "minor", "name": "C minor", "confidence": 0.0, "pitch_classes": {}}

    candidates = []
    total = sum(histogram.values()) or 1.0
    mode_list = list(SCALES.keys())
    for root in range(12):
        for mode, intervals in SCALES.items():
            scale = {(root + interval) % 12 for interval in intervals}
            in_key = sum(weight for pc, weight in histogram.items() if pc in scale)
            tonic = histogram[root]
            dominant = histogram[(root + 7) % 12]
            score = in_key + tonic * 0.35 + dominant * 0.1
            # Break ties by SCALES order: earlier modes (major, minor) preferred
            mode_priority = mode_list.index(mode)
            score_with_priority = score + (len(SCALES) - mode_priority) * 1e-9
            candidates.append((score_with_priority, root, mode, in_key / total))
    score, root, mode, coverage = max(candidates)
    del score
    return {
        "root": root,
        "mode": mode,
        "name": f"{NOTE_NAMES[root]} {mode}",
        "confidence": round(coverage, 3),
        "pitch_classes": {NOTE_NAMES[pc]: round(weight, 3) for pc, weight in sorted(histogram.items())},
    }


def key_symbol(key: Mapping[str, Any]) -> str:
    """Return THIRI-compatible compact key notation such as C or F#m.

    Modes beyond major/minor are shown with the full mode name (e.g. 'D dorian').
    """
    root = NOTE_NAMES[int(key["root"]) % 12]
    mode = str(key["mode"])
    if mode == "major":
        return root
    if mode == "minor":
        return root + "m"
    return f"{root} {mode}"


def _detect_chord_symbol(weights: Mapping[int, float]) -> dict[str, Any]:
    normalized = Counter(
        {int(pitch_class) % 12: max(0.0, float(weight)) for pitch_class, weight in weights.items()}
    )
    total = sum(normalized.values())
    if total <= 0.0:
        raise ValueError("Cannot detect a chord without pitch-class evidence")
    present = {pitch_class for pitch_class, weight in normalized.items() if weight / total >= 0.08}

    candidates = []
    for root in range(12):
        for suffix, intervals in CHORD_TEMPLATES:
            members = {(root + interval) % 12 for interval in intervals}
            coverage = sum(normalized[pitch_class] for pitch_class in members) / total
            completeness = len(present & members) / len(members)
            root_strength = normalized[root] / total
            extra = max(0.0, 1.0 - coverage)
            complexity_penalty = max(0, len(intervals) - 3) * 0.015
            score = (
                coverage * 0.7
                + completeness * 0.25
                + root_strength * 0.1
                - extra * 0.2
                - complexity_penalty
            )
            candidates.append((score, -len(intervals), -root, suffix, root, members))

    score, _, _, suffix, root, members = max(candidates)
    return {
        "symbol": NOTE_NAMES[root] + suffix,
        "root": NOTE_NAMES[root],
        "quality": suffix or "major",
        "pitch_classes": [NOTE_NAMES[pitch_class] for pitch_class in sorted(present)],
        "template_pitch_classes": [
            NOTE_NAMES[pitch_class] for pitch_class in sorted(members)
        ],
        "confidence": round(max(0.0, min(1.0, score)), 3),
    }


def detect_midi_chord_progression(
    context: dict[str, Any],
    *,
    beats_per_bar: float = 4.0,
) -> list[dict[str, Any]]:
    """Detect one chord candidate per non-empty bar of every MIDI clip."""
    if beats_per_bar <= 0.0:
        raise ValueError("beats_per_bar must be positive")
    progression = []
    for track in context.get("tracks", []):
        for clip in track.get("clips", []):
            notes = [
                note for note in clip.get("notes", []) if not bool(note.get("mute", False))
            ]
            if not notes:
                continue
            max_note_end = max(
                float(note.get("start_time", 0.0))
                + max(0.0, float(note.get("duration", 0.0)))
                for note in notes
            )
            clip_length = max(float(clip.get("length", 0.0)), max_note_end)
            bar_count = max(1, math.ceil(clip_length / beats_per_bar - 1e-9))
            for bar in range(bar_count):
                start = bar * beats_per_bar
                end = min(clip_length, start + beats_per_bar)
                weights: Counter[int] = Counter()
                midi_pitches = set()
                for note in notes:
                    note_start = float(note.get("start_time", 0.0))
                    note_end = note_start + max(0.0, float(note.get("duration", 0.0)))
                    overlap = max(0.0, min(note_end, end) - max(note_start, start))
                    if overlap <= 0.0:
                        continue
                    pitch = int(note["pitch"])
                    weights[pitch % 12] += overlap
                    midi_pitches.add(pitch)
                if not weights:
                    continue
                detected = _detect_chord_symbol(weights)
                progression.append(
                    {
                        "track_index": int(track.get("index", -1)),
                        "track_name": str(track.get("name", "")),
                        "view": str(clip.get("view", "")),
                        "clip_index": int(clip.get("index", -1)),
                        "clip_name": str(clip.get("name", "")),
                        "bar": bar,
                        "start_time": round(start, 6),
                        "duration": round(max(0.0, end - start), 6),
                        "midi_pitches": sorted(midi_pitches),
                        **detected,
                    }
                )
    return progression


def infer_key_by_bar(
    context: dict[str, Any],
    beats_per_bar: float = 4.0,
) -> list[tuple[float, dict[str, Any]]]:
    """Detect a key for each non-empty bar, returning (bar_start, key_dict) tuples.

    Each bar is analysed independently from the pitch-class evidence within
    its time window.  Bars with no notes are skipped.
    """
    notes = _flatten_notes(context)
    if not notes:
        return []

    max_note_end = max(
        float(note.get("start_time", 0.0)) + max(0.0, float(note.get("duration", 0.0)))
        for note in notes
    )
    bar_count = max(1, math.ceil(max_note_end / beats_per_bar - 1e-9))

    results: list[tuple[float, dict[str, Any]]] = []
    for bar in range(bar_count):
        bar_start = bar * beats_per_bar
        bar_end = min(max_note_end, bar_start + beats_per_bar)
        histogram: Counter[int] = Counter()
        for note in notes:
            note_start = float(note.get("start_time", 0.0))
            note_end = note_start + max(0.0, float(note.get("duration", 0.0)))
            overlap = max(0.0, min(note_end, bar_end) - max(note_start, bar_start))
            if overlap > 0.0:
                histogram[int(note["pitch"]) % 12] += max(0.125, overlap)
        if histogram:
            key = infer_key_from_pitch_class_weights(histogram)
            results.append((bar_start, key))
    return results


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


def _diatonic_triad(root: int, mode: str, degree: int) -> tuple[int, int, int]:
    scale = SCALES[mode]
    return tuple((root + scale[index % 7]) % 12 for index in (degree, degree + 2, degree + 4))


def _voice_triad(pitch_classes: tuple[int, int, int], previous: list[int] | None) -> list[int]:
    """Build a 3-note voicing that minimizes movement from the previous chord.

    Each inversion is tried in three octave positions.  The voicing with the
    smallest sum of per-voice semitone movement is selected.  Inversion
    structure is preserved — pitches are never re-sorted.
    """
    candidates: list[tuple[float, list[int]]] = []
    for inversion in range(3):
        ordered = pitch_classes[inversion:] + pitch_classes[:inversion]
        pitches = []
        for pitch_class in ordered:
            pitch = 48 + pitch_class
            while pitches and pitch <= pitches[-1]:
                pitch += 12
            while pitch > 67:
                pitch -= 12
            pitches.append(pitch)
        # Do NOT sort — preserve inversion structure (fixes P1-8 inversion bug)
        if previous is None:
            movement = 0.0
        else:
            movement = sum(abs(a - b) for a, b in zip(pitches, previous))
            # Slight bias toward narrow voicings
            movement += (max(pitches) - min(pitches)) * 0.01
        candidates.append((movement, pitches))
    return min(candidates, key=lambda item: (item[0], item[1]))[1]


def _triad_name(pitch_classes: tuple[int, int, int]) -> str:
    root, third, fifth = pitch_classes
    intervals = ((third - root) % 12, (fifth - root) % 12)
    suffix = {(4, 7): "", (3, 7): "m", (3, 6): "dim"}.get(intervals, "")
    return NOTE_NAMES[root] + suffix


def _compute_voice_leading_quality(
    voicings: list[list[int]],
) -> dict[str, Any]:
    """Score the quality of voice leading across a sequence of chord voicings.

    Returns a dict with total movement, per-voice averages, and a smoothness flag.
    """
    if len(voicings) < 2:
        return {
            "total_movement": 0,
            "max_step": 0,
            "mean_step": 0.0,
            "smooth": True,
            "voice_count": len(voicings[0]) if voicings else 0,
            "transitions": 0,
        }

    voice_count = len(voicings[0])
    transitions = len(voicings) - 1
    total_movement = 0
    max_step = 0
    for i in range(1, len(voicings)):
        movement = sum(abs(a - b) for a, b in zip(voicings[i], voicings[i - 1]))
        total_movement += movement
        max_step = max(max_step, movement)
    mean_step = total_movement / transitions

    return {
        "total_movement": total_movement,
        "max_step": max_step,
        "mean_step": round(mean_step, 2),
        "smooth": mean_step <= 4.0,
        "voice_count": voice_count,
        "transitions": transitions,
    }


def generate_vocal_chords(
    analysis: AudioHarmonicAnalysis,
    bars: int,
    *,
    beats_per_bar: float = 4.0,
    output_length_beats: float | None = None,
    seed: int = 0,
) -> dict[str, Any]:
    """Choose chords directly from beat-aligned vocal pitch-class evidence."""
    if bars < 1:
        raise ValueError("bars must be at least 1")
    if beats_per_bar <= 0.0:
        raise ValueError("beats_per_bar must be positive")
    if output_length_beats is None:
        output_length_beats = bars * beats_per_bar
    if output_length_beats <= 0.0:
        raise ValueError("output_length_beats must be positive")

    key = infer_key_from_pitch_class_weights(analysis.pitch_class_weights)
    root = int(key["root"])
    mode = str(key["mode"])
    rng = random.Random(seed)
    transition_bonus = {
        (0, 3): 0.6,
        (0, 4): 0.8,
        (0, 5): 0.5,
        (1, 4): 0.6,
        (3, 0): 0.6,
        (3, 4): 0.7,
        (4, 0): 1.0,
        (4, 5): 0.4,
        (5, 3): 0.6,
    }

    vocal_by_bar = []
    for bar in range(bars):
        bar_start = bar * beats_per_bar
        bar_end = min(float(output_length_beats), bar_start + beats_per_bar)
        weights: Counter[int] = Counter()
        for observation in analysis.observations:
            observation_end = observation.beat + observation.duration
            overlap = max(
                0.0,
                min(observation_end, bar_end) - max(observation.beat, bar_start),
            )
            if overlap:
                weights[observation.pitch_class] += overlap * observation.confidence
        vocal_by_bar.append(weights)

    paths = []
    for degree in range(7):
        chord = set(_diatonic_triad(root, mode, degree))
        fit = sum(weight * (1.5 if pitch_class in chord else -0.25) for pitch_class, weight in vocal_by_bar[0].items())
        tonic_bias = 0.35 if degree == 0 else 0.0
        paths.append((fit + tonic_bias + rng.random() * 1e-7, [degree]))
    for bar in range(1, bars):
        next_paths = []
        for degree in range(7):
            chord = set(_diatonic_triad(root, mode, degree))
            fit = sum(weight * (1.5 if pitch_class in chord else -0.25) for pitch_class, weight in vocal_by_bar[bar].items())
            for score, path in paths:
                transition = transition_bonus.get((path[-1], degree), 0.0)
                repeat_penalty = -0.25 if path[-1] == degree else 0.0
                next_paths.append((score + fit + transition + repeat_penalty, path + [degree]))
        best_by_degree = {}
        for score, path in next_paths:
            degree = path[-1]
            if degree not in best_by_degree or score > best_by_degree[degree][0]:
                best_by_degree[degree] = (score, path)
        paths = list(best_by_degree.values())
    _, degrees = max(paths, key=lambda item: item[0])

    generated = []
    chord_names = []
    previous_voicing = None
    voicings: list[list[int]] = []
    for bar, degree in enumerate(degrees):
        chord_start = bar * beats_per_bar
        chord_duration = min(beats_per_bar, float(output_length_beats) - chord_start)
        if chord_duration <= 0.0:
            break
        pitch_classes = _diatonic_triad(root, mode, degree)
        voicing = _voice_triad(pitch_classes, previous_voicing)
        previous_voicing = voicing
        voicings.append(voicing)
        chord_names.append(_triad_name(pitch_classes))
        for pitch in voicing:
            generated.append(
                {
                    "pitch": pitch,
                    "start_time": round(chord_start, 6),
                    "duration": round(chord_duration, 6),
                    "velocity": 76,
                }
            )
    return {
        "key": key,
        "kind": "chords",
        "bars": bars,
        "beats_per_bar": round(float(beats_per_bar), 6),
        "length_beats": round(float(output_length_beats), 6),
        "notes": generated,
        "degrees": degrees,
        "chords": chord_names,
        "voice_leading_quality": _compute_voice_leading_quality(voicings),
    }


def replace_generated_voicings(
    generated: dict[str, Any],
    midi_voicings: Sequence[Sequence[int]],
    *,
    velocity: int = 76,
) -> dict[str, Any]:
    """Replace locally voiced chords while preserving the generated timeline."""
    chords = list(generated.get("chords", []))
    if len(midi_voicings) != len(chords):
        raise ValueError("A MIDI voicing is required for every generated chord")
    beats_per_bar = float(generated["beats_per_bar"])
    output_length = float(generated["length_beats"])
    notes = []
    for index, voicing in enumerate(midi_voicings):
        start = index * beats_per_bar
        duration = min(beats_per_bar, output_length - start)
        if duration <= 0.0:
            break
        if not voicing:
            raise ValueError(f"THIRI returned an empty voicing for chord {index + 1}")
        for pitch in sorted({int(value) for value in voicing}):
            if not 0 <= pitch <= 127:
                raise ValueError("THIRI returned a MIDI pitch outside 0 through 127")
            notes.append(
                {
                    "pitch": pitch,
                    "start_time": round(start, 6),
                    "duration": round(duration, 6),
                    "velocity": int(velocity),
                }
            )
    return {**generated, "notes": notes}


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