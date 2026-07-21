import math

import pytest

from better_ableton_mcp.audio_analysis import (
    analyze_selected_audio,
    arrangement_beat_to_source_seconds,
    frames_to_harmonic_analysis,
    source_seconds_to_arrangement_beat,
)


def audio_context(**overrides):
    context = {
        "clip_start": 8.0,
        "start_marker": 0.0,
        "selection_start": 8.0,
        "selection_end": 12.0,
        "pitch_coarse": 0,
        "pitch_fine": 0,
        "warp_markers": [
            {"sample_time": 0.0, "beat_time": 0.0},
            {"sample_time": 2.0, "beat_time": 4.0},
        ],
    }
    context.update(overrides)
    return context


def test_warp_mapping_round_trips_arrangement_beats():
    context = audio_context()

    source_time = arrangement_beat_to_source_seconds(context, 10.5)

    assert source_time == pytest.approx(1.25)
    assert source_seconds_to_arrangement_beat(context, source_time) == pytest.approx(10.5)


def test_pitch_frames_become_audio_domain_evidence_and_apply_transposition():
    context = audio_context(pitch_coarse=2)
    c4 = 440.0 * 2 ** ((60 - 69) / 12)

    analysis = frames_to_harmonic_analysis(
        context,
        frequencies=[c4, c4, c4, math.nan],
        probabilities=[0.9, 0.92, 0.88, 0.0],
        source_times=[0.0, 0.125, 0.25, 0.375],
    )

    assert len(analysis.observations) == 3
    assert {observation.pitch_class for observation in analysis.observations} == {2}
    assert analysis.observations[0].beat == 0.0
    assert analysis.observations[0].duration == pytest.approx(0.25)
    assert analysis.pitch_class_weights[2] > 0.0


def test_low_confidence_frames_are_ignored():
    context = audio_context()
    a4 = 440.0

    analysis = frames_to_harmonic_analysis(
        context,
        frequencies=[a4, a4],
        probabilities=[0.4, 0.5],
        source_times=[0.0, 0.125],
        minimum_confidence=0.65,
    )

    assert analysis.observations == ()
    assert sum(analysis.pitch_class_weights) == 0.0


def test_analyzes_synthetic_monophonic_audio(tmp_path):
    np = pytest.importorskip("numpy")
    soundfile = pytest.importorskip("soundfile")
    pytest.importorskip("librosa")
    sample_rate = 22050
    duration = 2.0
    time = np.arange(int(sample_rate * duration)) / sample_rate
    audio = 0.25 * np.sin(2.0 * np.pi * 440.0 * time)
    path = tmp_path / "a4.wav"
    soundfile.write(path, audio, sample_rate)
    context = audio_context(
        selected_track_index=2,
        selected_track_name="Vocal",
        clip_index=0,
        clip_name="A4",
        file_path=str(path),
        warping=True,
        warp_mode=1,
    )

    result = analyze_selected_audio(context)

    assert result.voiced_frame_count >= 1
    assert {observation.pitch_class for observation in result.observations} == {9}
    assert result.track_name == "Vocal"
