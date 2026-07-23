import json

from better_ableton_mcp import server
from better_ableton_mcp.audio_analysis import AudioHarmonicAnalysis, PitchClassObservation
from better_ableton_mcp.thiri import ThiriError, ThiriResult


class MidiAbleton:
    def send_command(self, command, params=None):
        assert command == "get_midi_context"
        assert params["track_indices"] == [2]
        return {
            "tracks": [
                {
                    "index": 2,
                    "name": "Private Track Name",
                    "clips": [
                        {
                            "view": "session",
                            "index": 0,
                            "name": "Private Clip Name",
                            "length": 4.0,
                            "notes": [
                                {
                                    "pitch": pitch,
                                    "start_time": 0.0,
                                    "duration": 4.0,
                                    "mute": False,
                                }
                                for pitch in (60, 64, 67)
                            ],
                        }
                    ],
                }
            ],
            "note_count": 3,
            "truncated": False,
        }


class TheoryClient:
    def __init__(self):
        self.analyze_calls = []

    def analyze_chord(self, chord, *, key=""):
        self.analyze_calls.append((chord, key))
        return ThiriResult(
            {"symbol": chord, "numeral": "I", "function": "tonic"},
            quota_limit=1000,
            quota_used=12,
        )


def test_midi_progression_analysis_sends_only_symbols_and_key_to_thiri(monkeypatch):
    client = TheoryClient()
    monkeypatch.setattr(server, "get_ableton_connection", lambda: MidiAbleton())
    monkeypatch.setattr(server, "client_for_provider", lambda _provider: client)

    response = json.loads(
        server.analyze_midi_progression(
            None,
            track_indices=[2],
            theory_provider="thiri",
        )
    )

    assert client.analyze_calls == [("C", "C")]
    assert response["analysis_provider"] == "thiri"
    assert response["progression"][0]["theory"]["function"] == "tonic"
    assert response["thiri_quota"] == {"limit": 1000, "used": 12}


def test_auto_provider_falls_back_to_local_analysis(monkeypatch):
    class FailingClient:
        def analyze_chord(self, chord, *, key=""):
            del chord, key
            raise ThiriError("THIRI is unavailable or timed out")

    monkeypatch.setattr(server, "get_ableton_connection", lambda: MidiAbleton())
    monkeypatch.setattr(
        server, "client_for_provider", lambda _provider: FailingClient()
    )

    response = json.loads(
        server.analyze_midi_progression(
            None,
            track_indices=[2],
            theory_provider="auto",
        )
    )

    assert response["analysis_provider"] == "local"
    assert response["progression"][0]["symbol"] == "C"
    assert "provider_warning" in response


class AudioAbleton:
    def __init__(self):
        self.created_params = None

    def send_command(self, command, params=None):
        if command == "get_selected_audio_context":
            return {
                "selected_track_index": 3,
                "selected_track_name": "Vocal",
                "clip_index": 1,
                "clip_name": "Verse",
                "selection_source": "detail_clip",
                "selection_start": 8.0,
                "selection_end": 16.0,
                "signature_numerator": 4,
                "signature_denominator": 4,
            }
        if command == "create_generated_midi_clip":
            self.created_params = params
            return {"track_index": 6, "view": "arrangement"}
        raise AssertionError(f"Unexpected command: {command}")


class VoicingClient:
    def __init__(self):
        self.calls = []

    def generate_voicing(
        self,
        chord,
        *,
        style,
        octave,
        previous_notes,
        key_context,
    ):
        self.calls.append(
            {
                "chord": chord,
                "style": style,
                "octave": octave,
                "previous_notes": previous_notes,
                "key_context": key_context,
            }
        )
        index = len(self.calls)
        return ThiriResult(
            {
                "notes": [f"C{index + 2}", f"E{index + 2}", f"G{index + 2}"],
                "midi": [48 + index, 52 + index, 55 + index, 59 + index],
                "voiceLeadingScore": 0.9,
            }
        )


def test_selected_audio_uses_thiri_voicings_for_generated_midi(monkeypatch):
    ableton = AudioAbleton()
    client = VoicingClient()
    observations = (
        PitchClassObservation(0.0, 4.0, 0, 0.9),
        PitchClassObservation(4.0, 4.0, 7, 0.9),
    )
    analysis = AudioHarmonicAnalysis(
        track_index=3,
        track_name="Vocal",
        clip_index=1,
        clip_name="Verse",
        selection_length_beats=8.0,
        observations=observations,
        pitch_class_weights=(3.6,) + (0.0,) * 6 + (3.6,) + (0.0,) * 4,
        mean_confidence=0.9,
    )
    monkeypatch.setattr(server, "get_ableton_connection", lambda: ableton)
    monkeypatch.setattr(server, "client_for_provider", lambda _provider: client)
    monkeypatch.setattr(
        server, "analyze_selected_audio", lambda *_args, **_kwargs: analysis
    )

    response = json.loads(
        server.generate_chords_for_selected_audio(
            None,
            theory_provider="thiri",
            voicing_style="drop-2",
        )
    )

    assert response["theory_provider"] == "thiri"
    assert response["voicing_style"] == "drop-2"
    assert len(client.calls) == 2
    assert client.calls[1]["previous_notes"] == ["C3", "E3", "G3"]
    assert len(ableton.created_params["notes"]) == 8


def test_explicit_thiri_failure_does_not_create_a_midi_clip(monkeypatch):
    class FailingVoicingClient:
        def generate_voicing(self, *_args, **_kwargs):
            raise ThiriError("THIRI is unavailable or timed out")

    ableton = AudioAbleton()
    analysis = AudioHarmonicAnalysis(
        track_index=3,
        track_name="Vocal",
        clip_index=1,
        clip_name="Verse",
        selection_length_beats=4.0,
        observations=(PitchClassObservation(0.0, 4.0, 0, 0.9),),
        pitch_class_weights=(3.6,) + (0.0,) * 11,
        mean_confidence=0.9,
    )
    monkeypatch.setattr(server, "get_ableton_connection", lambda: ableton)
    monkeypatch.setattr(
        server, "client_for_provider", lambda _provider: FailingVoicingClient()
    )
    monkeypatch.setattr(
        server, "analyze_selected_audio", lambda *_args, **_kwargs: analysis
    )

    response = server.generate_chords_for_selected_audio(
        None,
        theory_provider="thiri",
    )

    assert "THIRI is unavailable" in response
    assert ableton.created_params is None
