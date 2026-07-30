from better_ableton_mcp.audio_analysis import AudioHarmonicAnalysis, PitchClassObservation
from better_ableton_mcp.harmony import (
    _compute_voice_leading_quality,
    detect_midi_chord_progression,
    generate_accompaniment,
    generate_vocal_chords,
    infer_key,
    infer_key_by_bar,
    key_symbol,
    replace_generated_voicings,
)


def context(notes):
    return {"tracks": [{"clips": [{"notes": notes}]}]}


def test_infers_c_major_from_diatonic_material():
    notes = [
        {"pitch": pitch, "duration": duration, "start_time": index}
        for index, (pitch, duration) in enumerate([(60, 4), (64, 2), (67, 3), (65, 1), (69, 1), (71, 1)])
    ]
    result = infer_key(context(notes))
    assert result["name"] == "C major"
    assert result["confidence"] == 1.0


def test_generated_melody_is_repeatable_and_in_key():
    source = context([{"pitch": 57, "duration": 4, "start_time": 0}, {"pitch": 60, "duration": 2, "start_time": 1}, {"pitch": 64, "duration": 2, "start_time": 2}])
    first = generate_accompaniment(source, "melody", 4, seed=19)
    second = generate_accompaniment(source, "melody", 4, seed=19)
    assert first["notes"] == second["notes"]
    assert first["notes"]
    allowed = {(first["key"]["root"] + interval) % 12 for interval in (0, 2, 3, 5, 7, 8, 10)}
    if first["key"]["mode"] == "major":
        allowed = {(first["key"]["root"] + interval) % 12 for interval in (0, 2, 4, 5, 7, 9, 11)}
    assert all(note["pitch"] % 12 in allowed for note in first["notes"])


def test_chords_fill_requested_length():
    source = context([{"pitch": 60, "duration": 2, "start_time": 0}, {"pitch": 63, "duration": 2, "start_time": 1}, {"pitch": 67, "duration": 2, "start_time": 2}])
    result = generate_accompaniment(source, "chords", 8)
    assert len(result["notes"]) == 24
    assert max(note["start_time"] for note in result["notes"]) == 28.0


def test_vocal_chords_favor_sustained_vocal_pitch_and_are_repeatable():
    pitch_classes = (0, 4, 7, 0)
    weights = [0.0] * 12
    observations = []
    for bar, pitch_class in enumerate(pitch_classes):
        observations.append(PitchClassObservation(bar * 4.0, 4.0, pitch_class, 0.95))
        weights[pitch_class] += 3.8
    source = AudioHarmonicAnalysis(
        track_index=2,
        track_name="Vocal",
        clip_index=0,
        clip_name="Verse",
        selection_length_beats=16.0,
        observations=tuple(observations),
        pitch_class_weights=tuple(weights),
        mean_confidence=0.95,
    )

    first = generate_vocal_chords(source, 4, seed=9)
    second = generate_vocal_chords(source, 4, seed=9)

    assert first == second
    for bar, vocal_pitch_class in enumerate(pitch_classes):
        chord_pitch_classes = {
            note["pitch"] % 12
            for note in first["notes"]
            if note["start_time"] == float(bar * 4)
        }
        assert vocal_pitch_class in chord_pitch_classes


def test_vocal_chords_trim_the_last_chord_to_selected_audio_length():
    source = AudioHarmonicAnalysis(
        track_index=2,
        track_name="Vocal",
        clip_index=0,
        clip_name="Phrase",
        selection_length_beats=10.0,
        observations=(PitchClassObservation(0.0, 10.0, 0, 0.9),),
        pitch_class_weights=(9.0,) + (0.0,) * 11,
        mean_confidence=0.9,
    )

    result = generate_vocal_chords(source, 3, output_length_beats=10.0)

    final_notes = [note for note in result["notes"] if note["start_time"] == 8.0]
    assert final_notes
    assert {note["duration"] for note in final_notes} == {2.0}


def test_detects_bar_level_chords_from_midi_without_external_service():
    midi_context = {
        "tracks": [
            {
                "index": 4,
                "name": "Keys",
                "clips": [
                    {
                        "view": "arrangement",
                        "index": 1,
                        "name": "Verse",
                        "length": 8.0,
                        "notes": [
                            {"pitch": pitch, "start_time": start, "duration": 4.0}
                            for start, pitches in (
                                (0.0, (60, 64, 67, 71)),
                                (4.0, (62, 65, 69)),
                            )
                            for pitch in pitches
                        ],
                    }
                ],
            }
        ]
    }

    progression = detect_midi_chord_progression(midi_context)

    assert [chord["symbol"] for chord in progression] == ["Cmaj7", "Dm"]
    assert progression[0]["track_index"] == 4
    assert progression[1]["start_time"] == 4.0


def test_replaces_local_triads_with_provider_midi_voicings():
    source = AudioHarmonicAnalysis(
        track_index=2,
        track_name="Vocal",
        clip_index=0,
        clip_name="Phrase",
        selection_length_beats=6.0,
        observations=(PitchClassObservation(0.0, 6.0, 0, 0.9),),
        pitch_class_weights=(5.4,) + (0.0,) * 11,
        mean_confidence=0.9,
    )
    generated = generate_vocal_chords(source, 2, output_length_beats=6.0)

    replaced = replace_generated_voicings(
        generated,
        ((48, 55, 59, 64), (50, 57, 60, 65)),
    )

    assert len(replaced["notes"]) == 8
    second_chord = [note for note in replaced["notes"] if note["start_time"] == 4.0]
    assert {note["duration"] for note in second_chord} == {2.0}
    assert {note["pitch"] for note in second_chord} == {50, 57, 60, 65}


def test_prefers_major_over_dorian_when_tied():
    """Mode-priority tie-breaking: C major beats D dorian when pitch classes tie.

    D dorian and C major share all pitch classes, so the score is equal.
    Mode priority (major first in SCALES) breaks the tie.
    """
    # C major scale notes — also diatonic to D dorian
    notes = [
        {"pitch": pitch, "duration": 2, "start_time": 0}
        for pitch in (60, 62, 64, 65, 67, 69, 71)  # C D E F G A B
    ]
    result = infer_key(context(notes))
    assert result["mode"] == "major"
    assert result["name"] == "C major"


def test_infers_phrygian_from_phrygian_material():
    """E phrygian detected when E is the clear tonic.

    E phrygian and A natural minor share identical pitch classes
    (both are modes of C major). The tonic bonus breaks the tie:
    heavily weighting E makes E phrygian win over A minor.
    """
    notes = [
        {"pitch": 64, "duration": 6.0, "start_time": 0},   # E — heavy tonic
        {"pitch": 65, "duration": 1.0, "start_time": 0},   # F
        {"pitch": 69, "duration": 1.0, "start_time": 0},   # A
        {"pitch": 71, "duration": 1.0, "start_time": 0},   # B
    ]
    result = infer_key(context(notes))
    assert result["root"] == 4  # E
    assert result["mode"] == "phrygian"
    assert result["name"] == "E phrygian"


def test_key_symbol_shows_modes():
    assert key_symbol({"root": 0, "mode": "major"}) == "C"
    assert key_symbol({"root": 0, "mode": "minor"}) == "Cm"
    assert key_symbol({"root": 2, "mode": "dorian"}) == "D dorian"
    assert key_symbol({"root": 4, "mode": "phrygian"}) == "E phrygian"


def test_infer_key_by_bar_returns_per_bar_keys():
    midi_context = {
        "tracks": [
            {
                "clips": [
                    {
                        "notes": [
                            {"pitch": 60, "start_time": 0.0, "duration": 2.0},   # C
                            {"pitch": 64, "start_time": 0.0, "duration": 2.0},   # E
                            {"pitch": 57, "start_time": 4.0, "duration": 2.0},   # A
                            {"pitch": 61, "start_time": 4.0, "duration": 2.0},   # C#
                        ]
                    }
                ]
            }
        ]
    }
    results = infer_key_by_bar(midi_context, beats_per_bar=4.0)
    assert len(results) == 2
    bar0_key, bar1_key = results[0][1], results[1][1]
    assert bar0_key["root"] == 0  # C major
    assert bar1_key["root"] == 9  # A major
    assert results[0][0] == 0.0
    assert results[1][0] == 4.0


def test_infer_key_by_bar_empty_returns_empty():
    assert infer_key_by_bar({"tracks": [{"clips": [{"notes": []}]}]}) == []


def test_detects_extended_chord_types():
    midi_context = {
        "tracks": [
            {
                "index": 1,
                "name": "Keys",
                "clips": [
                    {
                        "view": "arrangement",
                        "index": 0,
                        "name": "Test",
                        "length": 4.0,
                        "notes": [
                            {"pitch": pitch, "start_time": 0.0, "duration": 4.0}
                            for pitch in (62, 65, 69, 72)  # Dm7
                        ],
                    }
                ],
            }
        ]
    }
    progression = detect_midi_chord_progression(midi_context)
    assert progression[0]["symbol"] == "Dm7"


def test_voice_leading_quality_in_output():
    source = AudioHarmonicAnalysis(
        track_index=2,
        track_name="Vocal",
        clip_index=0,
        clip_name="Phrase",
        selection_length_beats=8.0,
        observations=(
            PitchClassObservation(0.0, 4.0, 0, 0.9),
            PitchClassObservation(4.0, 4.0, 7, 0.9),
        ),
        pitch_class_weights=(4.0, 0, 0, 0, 0, 0, 0, 4.0, 0, 0, 0, 0),
        mean_confidence=0.9,
    )
    result = generate_vocal_chords(source, 2, seed=0)
    assert "voice_leading_quality" in result
    vq = result["voice_leading_quality"]
    assert vq["transitions"] == 1
    assert vq["voice_count"] == 3
    assert isinstance(vq["total_movement"], int)
    assert isinstance(vq["mean_step"], float)
    assert vq["mean_step"] > 0  # movement happened between chords
    assert isinstance(vq["smooth"], bool)


def test_voice_leading_quality_single_chord():
    vq = _compute_voice_leading_quality([[60, 64, 67]])
    assert vq["total_movement"] == 0
    assert vq["max_step"] == 0
    assert vq["mean_step"] == 0.0
    assert vq["smooth"] is True
    assert vq["voice_count"] == 3
    assert vq["transitions"] == 0
