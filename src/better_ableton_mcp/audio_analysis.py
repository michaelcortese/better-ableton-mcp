"""Local, audio-native harmonic analysis for selected Ableton clips."""

from __future__ import annotations

import math
import os
from dataclasses import dataclass
from statistics import median
from typing import Any, Iterable, Sequence


ANALYSIS_SAMPLE_RATE = 22_050
MAX_ANALYSIS_SECONDS = 300.0


@dataclass(frozen=True)
class PitchClassObservation:
    """A voiced audio frame positioned on the selected clip's beat timeline."""

    beat: float
    duration: float
    pitch_class: int
    confidence: float


@dataclass(frozen=True)
class AudioHarmonicAnalysis:
    """Harmonic evidence extracted directly from audio, without MIDI note events."""

    track_index: int
    track_name: str
    clip_index: int
    clip_name: str
    selection_length_beats: float
    observations: tuple[PitchClassObservation, ...]
    pitch_class_weights: tuple[float, ...]
    mean_confidence: float

    @property
    def voiced_frame_count(self) -> int:
        return len(self.observations)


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


def frames_to_harmonic_analysis(
    context: dict[str, Any],
    frequencies: Iterable[float],
    probabilities: Iterable[float],
    source_times: Iterable[float],
    *,
    minimum_confidence: float = 0.65,
) -> AudioHarmonicAnalysis:
    """Turn pitch-detector frames into beat-aligned pitch-class evidence.

    The result deliberately contains no MIDI-note representation. Frequencies
    are reduced to octave-independent pitch classes because chord selection
    needs harmonic membership and duration, not a transcription.
    """
    transpose = float(context.get("pitch_coarse", 0.0)) + float(
        context.get("pitch_fine", 0.0)
    ) / 100.0
    selection_start = float(context["selection_start"])
    selection_end = float(context["selection_end"])
    selection_length = selection_end - selection_start
    if selection_length <= 0.0:
        raise ValueError("The selected audio range must have positive length")

    frames = list(zip(frequencies, probabilities, source_times))
    source_steps = [
        float(right[2]) - float(left[2])
        for left, right in zip(frames, frames[1:])
        if float(right[2]) > float(left[2])
    ]
    default_source_step = median(source_steps) if source_steps else 256.0 / ANALYSIS_SAMPLE_RATE
    observations: list[PitchClassObservation] = []
    pitch_class_weights = [0.0] * 12

    for index, (frequency_value, probability_value, source_time_value) in enumerate(frames):
        frequency = float(frequency_value)
        probability = float(probability_value)
        source_time = float(source_time_value)
        if (
            not math.isfinite(frequency)
            or frequency <= 0.0
            or not math.isfinite(probability)
            or probability < minimum_confidence
        ):
            continue

        global_beat = source_seconds_to_arrangement_beat(context, source_time)
        if global_beat < selection_start - 1e-6 or global_beat >= selection_end:
            continue
        next_source_time = (
            float(frames[index + 1][2])
            if index + 1 < len(frames)
            else source_time + default_source_step
        )
        next_global_beat = source_seconds_to_arrangement_beat(context, next_source_time)
        duration = max(0.0, min(selection_end, next_global_beat) - max(selection_start, global_beat))
        if duration <= 1e-9:
            continue

        semitones_from_c = 9.0 + 12.0 * math.log2(frequency / 440.0) + transpose
        pitch_class = int(round(semitones_from_c)) % 12
        observation = PitchClassObservation(
            beat=round(max(0.0, global_beat - selection_start), 6),
            duration=round(duration, 6),
            pitch_class=pitch_class,
            confidence=round(probability, 4),
        )
        observations.append(observation)
        pitch_class_weights[pitch_class] += duration * probability

    mean_confidence = (
        sum(observation.confidence for observation in observations) / len(observations)
        if observations
        else 0.0
    )
    return AudioHarmonicAnalysis(
        track_index=int(context.get("selected_track_index", -1)),
        track_name=str(context.get("selected_track_name", "Selected audio")),
        clip_index=int(context.get("clip_index", -1)),
        clip_name=str(context.get("clip_name", "Selected audio")),
        selection_length_beats=selection_length,
        observations=tuple(observations),
        pitch_class_weights=tuple(round(weight, 6) for weight in pitch_class_weights),
        mean_confidence=round(mean_confidence, 4),
    )


def analyze_selected_audio(
    context: dict[str, Any], *, minimum_confidence: float = 0.65
) -> AudioHarmonicAnalysis:
    """Extract beat-aligned harmonic evidence directly from a warped vocal clip."""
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
    analysis_duration = source_end - analysis_start
    if analysis_duration <= 0.0:
        raise ValueError("The selected audio range falls before the start of the source file")
    if analysis_duration > MAX_ANALYSIS_SECONDS:
        raise ValueError(
            f"The selected audio range is longer than the {int(MAX_ANALYSIS_SECONDS)}-second "
            "analysis limit; select a shorter phrase"
        )

    try:
        import librosa
        import numpy as np
    except ImportError as exc:  # pragma: no cover - installation error path
        raise RuntimeError('Audio analysis dependencies are missing; install ".[audio]"') from exc

    audio, sample_rate = librosa.load(
        path,
        sr=ANALYSIS_SAMPLE_RATE,
        mono=True,
        offset=analysis_start,
        duration=analysis_duration,
    )
    if not len(audio):
        raise ValueError("The selected audio range contains no readable samples")
    hop_length = 256
    frequencies, _, probabilities = librosa.pyin(
        audio,
        fmin=librosa.note_to_hz("A1"),
        fmax=librosa.note_to_hz("C7"),
        sr=sample_rate,
        frame_length=2048,
        hop_length=hop_length,
        fill_na=np.nan,
    )
    relative_times = librosa.frames_to_time(
        np.arange(len(frequencies)), sr=sample_rate, hop_length=hop_length
    )
    analysis = frames_to_harmonic_analysis(
        context,
        frequencies,
        probabilities,
        relative_times + analysis_start,
        minimum_confidence=minimum_confidence,
    )
    if not analysis.observations:
        raise ValueError(
            "No reliable vocal pitches were detected; lower minimum_pitch_confidence "
            "or choose a clearer monophonic phrase"
        )
    return analysis
