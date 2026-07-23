import json

from better_ableton_mcp import server
from better_ableton_mcp.audio_analysis import AudioHarmonicAnalysis, PitchClassObservation


class FakeAbleton:
    def __init__(self):
        self.commands = []

    def send_command(self, command, params=None):
        self.commands.append((command, params or {}))
        if command == "get_selected_audio_context":
            return {
                "selected_track_index": 3,
                "selected_track_name": "Lead Vocal",
                "clip_index": 1,
                "clip_name": "Verse",
                "selection_source": "arrangement_loop",
                "selection_start": 32.0,
                "selection_end": 48.0,
                "signature_numerator": 4,
                "signature_denominator": 4,
            }
        if command == "create_generated_midi_clip":
            return {
                "track_index": 9,
                "view": "arrangement",
                "destination_time": params["destination_time"],
            }
        raise AssertionError(f"Unexpected command: {command}")


def test_selected_audio_tool_analyzes_then_creates_aligned_arrangement_clip(monkeypatch):
    ableton = FakeAbleton()
    observations = tuple(
        PitchClassObservation(bar * 4.0, 4.0, pitch_class, 0.9)
        for bar, pitch_class in enumerate((0, 4, 7, 0))
    )
    weights = [0.0] * 12
    for observation in observations:
        weights[observation.pitch_class] += observation.duration * observation.confidence
    context = AudioHarmonicAnalysis(
        track_index=3,
        track_name="Lead Vocal",
        clip_index=1,
        clip_name="Verse",
        selection_length_beats=16.0,
        observations=observations,
        pitch_class_weights=tuple(weights),
        mean_confidence=0.9,
    )
    monkeypatch.setattr(server, "get_ableton_connection", lambda: ableton)
    monkeypatch.setattr(server, "analyze_selected_audio", lambda *_args, **_kwargs: context)
    monkeypatch.setattr(server, "client_for_provider", lambda _provider: None)

    response = json.loads(server.generate_chords_for_selected_audio(None, bars=4, seed=7))

    assert [command for command, _ in ableton.commands] == [
        "get_selected_audio_context",
        "create_generated_midi_clip",
    ]
    assert ableton.commands[0][1]["selection_mode"] == "clip"
    create_params = ableton.commands[1][1]
    assert create_params["destination_time"] == 32.0
    assert create_params["length"] == 16.0
    assert len(create_params["notes"]) == 12
    assert response["status"] == "created"
    assert response["selection"]["clip_name"] == "Verse"
    assert response["analysis_mode"] == "direct_audio_pitch_class"
    assert response["bars"] == 4
