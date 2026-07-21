"""Local monophonic pitch analysis for selected Ableton audio clips."""

from __future__ import annotations

import math
import os
from typing import Any, Iterable, Sequence


def _interpolate(value: float, points: Sequence[tuple[float, float]]) -> float:
    """Piecewise-linear interpolation with linear extrapolation at the edges."""
    if len(points) < 2:
        raise ValueError("At least two warp markers are required")
    ordered = sorted((float(x), float(y)) for x, y in points)
    left, right = ordered[0], ordered[1]
    if value >= ordered[-1][0]:
        left, right = ordered[-2], ordered[-1]
    else:
        for candidate_left, candidate_right in zip(ordered, ordered[1:]):
            if candidate_left[0] <= value <= candidate_right[0]:
                left, right = candidate_left, candidate_right
                break
    width = right[0] - left[0]
    if abs(width) < 1e-9:
        return left[1]
    return left[1] + (value - left[0]) * (right[1] - left[1]) / width


def arrangement_beat_to_source_seconds(context: dict[str, Any], beat: float) -> float:
    clip_beat = float(context["start_marker"]) + (float(beat) - float(context["clip_start"]))
    markers = [
        (float(marker["beat_time"]), float(marker["sample_time"]))
        for marker in context.get("warp_markers", [])
    ]
    return _interpolate(clip_beat, markers)


def source_seconds_to_arrangement_beat(context: dict[str, Any], seconds: float) -> float:
    markers = [
        (float(marker["sample_time"]), float(marker["beat_time"]))
        for marker in context.get("warp_markers", [])
    ]
    clip_beat = _interpolate(float(seconds), markers)
    return float(context["clip_start"]) + clip_beat - float(context["start_marker"])


def frames_to_notes(
    context: dict[str, Any],
    frequencies: Iterable[float],
    probabilities: Iterable[float],
    source_times: Iterable[float],
    *,
    minimum_confidence: float = 0.65,
) -> list[dict[str, Any]]:
    """Merge voiced pitch frames into the existing normalized MIDI-note shape."""
    transpose = float(context.get("pitch_coarse", 0.0)) + float(
        context.get("pitch_fine", 0.0)
    ) / 100.0
    selection_start = float(context["selection_start"])
    selection_end = float(context["selection_end"])
    frames = []
    for frequency, probability, source_time in zip(frequencies, probabilities, source_times):
        frequency = float(frequency)
        probability = float(probability)
        if (
            not math.isfinite(frequency)
            or frequency <= 0.0
            or not math.isfinite(probability)
            or probability < minimum_confidence
        ):
            continue
        global_beat = source_seconds_to_arrangement_beat(context, float(source_time))
        if global_beat < selection_start - 1e-6 or global_beat > selection_end + 1e-6:
            continue
        pitch = int(round(69.0 + 12.0 * math.log2(frequency / 440.0) + transpose))
        frames.append((max(0, min(127, pitch)), global_beat - selection_start, probability))

    if not frames:
        return []
    frames.sort(key=lambda item: item[1])
    positive_steps = [
        right[1] - left[1]
        for left, right in zip(frames, frames[1:])
        if right[1] > left[1]
    ]
    typical_step = sorted(positive_steps)[len(positive_steps) // 2] if positive_steps else 0.125
    max_gap = max(0.125, typical_step * 1.75)

    groups: list[list[tuple[int, float, float]]] = []
    for frame in frames:
        if not groups or frame[0] != groups[-1][-1][0] or frame[1] - groups[-1][-1][1] > max_gap:
            groups.append([frame])
        else:
            groups[-1].append(frame)

    notes = []
    selection_length = selection_end - selection_start
    for group in groups:
        start = group[0][1]
        end = min(selection_length, group[-1][1] + typical_step)
        duration = end - start
        if duration < 0.125:
            continue
        confidence = sum(item[2] for item in group) / len(group)
        notes.append(
            {
                "pitch": group[0][0],
                "start_time": round(start, 6),
                "duration": round(duration, 6),
                "velocity": round(64.0 + confidence * 40.0, 2),
                "mute": False,
                "confidence": round(confidence, 4),
            }
        )
    return notes


def analyze_selected_audio(
    context: dict[str, Any], *, minimum_confidence: float = 0.65
) -> dict[str, Any]:
    """Analyze a warped vocal region locally and return a MIDI analysis context."""
    if not bool(context.get("warping", False)):
        raise ValueError("Selected audio must have Warp enabled")
    if int(context.get("warp_mode", -1)) == 3:
        raise ValueError("Re-Pitch warp mode is not supported; use Tones, Complex, or Complex Pro")
    path = os.path.abspath(os.path.expanduser(str(context.get("file_path", ""))))
    if not path or not os.path.isfile(path):
        raise ValueError("The selected audio file is unavailable to the MCP server")
    if len(context.get("warp_markers", [])) < 2:
        raise ValueError("The selected audio clip needs at least two warp markers")

    source_start = arrangement_beat_to_source_seconds(context, context["selection_start"])
    source_end = arrangement_beat_to_source_seconds(context, context["selection_end"])
    if source_end <= source_start:
        raise ValueError("The selected audio range has invalid warp-marker timing")
    analysis_start = max(0.0, source_start)
    if source_end <= analysis_start:
        raise ValueError("The selected audio range falls before the start of the source file")

    try:
        import librosa
        import numpy as np
    except ImportError as exc:  # pragma: no cover - installation error path
        raise RuntimeError('Audio analysis dependencies are missing; install ".[audio]"') from exc

    audio, sample_rate = librosa.load(
        path,
        sr=None,
        mono=True,
        offset=analysis_start,
        duration=source_end - analysis_start,
    )
    if not len(audio):
        raise ValueError("The selected audio range contains no readable samples")
    hop_length = 256
    frequencies, _, probabilities = librosa.pyin(
        audio,
        fmin=librosa.note_to_hz("C2"),
        fmax=librosa.note_to_hz("C7"),
        sr=sample_rate,
        frame_length=2048,
        hop_length=hop_length,
        fill_na=np.nan,
    )
    relative_times = librosa.frames_to_time(
        np.arange(len(frequencies)), sr=sample_rate, hop_length=hop_length
    )
    source_times = relative_times + analysis_start
    notes = frames_to_notes(
        context,
        frequencies,
        probabilities,
        source_times,
        minimum_confidence=minimum_confidence,
    )
    if not notes:
        raise ValueError(
            "No reliable vocal pitches were detected; lower minimum_pitch_confidence "
            "or choose a clearer monophonic phrase"
        )
    return {
        "tracks": [
            {
                "index": int(context["selected_track_index"]),
                "name": context.get("selected_track_name", "Selected audio"),
                "clips": [
                    {
                        "view": "arrangement",
                        "index": int(context["clip_index"]),
                        "name": context.get("clip_name", "Selected audio"),
                        "length": float(context["selection_end"])
                        - float(context["selection_start"]),
                        "notes": notes,
                    }
                ],
            }
        ],
        "note_count": len(notes),
        "truncated": False,
    }
