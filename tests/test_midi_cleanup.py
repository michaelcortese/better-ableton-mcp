from ableton_organizer_mcp.midi_cleanup import (
    clean_converted_notes,
    clean_midi_context,
    detect_conversion_mode,
)


def note(pitch, start, duration=0.5, velocity=90):
    return {"pitch": pitch, "start_time": start, "duration": duration, "velocity": velocity}


def test_detects_harmony_and_melody():
    melody = [note(60, 0), note(62, 1), note(64, 2)]
    harmony = [note(60, 0), note(64, 0), note(67, 0), note(62, 1), note(65, 1), note(69, 1)]
    assert detect_conversion_mode(melody) == "melody"
    assert detect_conversion_mode(harmony) == "harmony"


def test_removes_short_isolated_blip_but_keeps_phrase():
    notes = [note(60, 0), note(62, 1), note(64, 2), note(96, 7.75, 0.02, 12)]
    result = clean_converted_notes(notes, mode="melody", strength=0.6)
    assert [item["pitch"] for item in result["notes"]] == [60, 62, 64]
    assert result["stats"]["removed"] == 1


def test_melody_removes_simultaneous_harmonic_ghost():
    notes = [note(60, 0, 1.0), note(72, 0, 0.08, 35), note(62, 1, 1.0)]
    result = clean_converted_notes(notes, mode="melody", strength=0.55)
    assert [item["pitch"] for item in result["notes"]] == [60, 62]


def test_harmony_preserves_chords():
    notes = [note(60, 0), note(64, 0), note(67, 0), note(62, 1), note(65, 1), note(69, 1)]
    result = clean_converted_notes(notes, mode="harmony")
    assert len(result["notes"]) == 6


def test_merges_overlapping_same_pitch_fragments():
    notes = [note(60, 0, 0.6), note(60, 0.5, 0.7), note(62, 2, 0.5)]
    result = clean_converted_notes(notes, mode="melody")
    merged = next(item for item in result["notes"] if item["pitch"] == 60)
    assert merged["duration"] == 1.2
    assert result["stats"]["merged_fragments"] == 1


def test_context_preserves_clip_addresses():
    context = {
        "tracks": [
            {
                "index": 3,
                "name": "Converted Harmony",
                "clips": [{"view": "arrangement", "index": 2, "name": "Take", "notes": [note(60, 0)]}],
            }
        ]
    }
    result = clean_midi_context(context, mode="harmony")
    assert result["clips"][0]["track_index"] == 3
    assert result["clips"][0]["view"] == "arrangement"
    assert result["clips"][0]["clip_index"] == 2

