from better_ableton_mcp.audio_analysis import AudioHarmonicAnalysis, PitchClassObservation
from better_ableton_mcp.harmony import generate_accompaniment, generate_vocal_chords, infer_key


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
