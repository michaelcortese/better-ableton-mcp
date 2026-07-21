import importlib.util
import sys
import types
from pathlib import Path


class _ControlSurface:
    pass


framework = types.ModuleType("_Framework")
control_surface = types.ModuleType("_Framework.ControlSurface")
control_surface.ControlSurface = _ControlSurface
framework.ControlSurface = control_surface
sys.modules.setdefault("_Framework", framework)
sys.modules.setdefault("_Framework.ControlSurface", control_surface)

script_path = Path(__file__).parents[1] / "BetterAbletonMCP_Remote_Script" / "__init__.py"
spec = importlib.util.spec_from_file_location("better_ableton_remote_script", script_path)
remote_script = importlib.util.module_from_spec(spec)
spec.loader.exec_module(remote_script)


class MidiNote:
    def __init__(self, pitch, start_time, duration, velocity, mute=False):
        self.pitch = pitch
        self.start_time = start_time
        self.duration = duration
        self.velocity = velocity
        self.mute = mute


def test_normalizes_object_based_midi_note():
    note = MidiNote(64, 1.5, 0.75, 91, True)

    assert remote_script._normalize_midi_note(note) == {
        "pitch": 64,
        "start_time": 1.5,
        "duration": 0.75,
        "velocity": 91.0,
        "mute": True,
    }


def test_midi_context_reads_arrangement_only_object_notes():
    clip = types.SimpleNamespace(
        is_midi_clip=True,
        name="Serum Lead",
        length=8.0,
        get_all_notes_extended=lambda: (MidiNote(60, 0.0, 1.0, 100),),
    )
    track = types.SimpleNamespace(
        name="Serum",
        is_foldable=False,
        clip_slots=[],
        arrangement_clips=[clip],
    )
    instance = remote_script.BetterAbletonMCP.__new__(remote_script.BetterAbletonMCP)
    instance._song = types.SimpleNamespace(tracks=[track])

    result = instance._get_midi_context([0], "both", 4096)

    assert result["note_count"] == 1
    assert result["tracks"][0]["clips"][0]["view"] == "arrangement"
    assert result["tracks"][0]["clips"][0]["notes"][0]["pitch"] == 60


def test_selected_audio_context_uses_loop_intersection():
    markers = [
        types.SimpleNamespace(sample_time=0.0, beat_time=0.0),
        types.SimpleNamespace(sample_time=8.0, beat_time=16.0),
    ]
    clip = types.SimpleNamespace(
        is_audio_clip=True,
        name="Lead Vocal",
        file_path="/tmp/vocal.wav",
        start_time=16.0,
        end_time=32.0,
        warping=True,
        warp_mode=1,
        warp_markers=markers,
        start_marker=0.0,
        pitch_coarse=0,
        pitch_fine=0,
    )
    track = types.SimpleNamespace(name="Vocal", arrangement_clips=[clip])
    instance = remote_script.BetterAbletonMCP.__new__(remote_script.BetterAbletonMCP)
    instance._song = types.SimpleNamespace(
        tracks=[track],
        view=types.SimpleNamespace(selected_track=track, detail_clip=clip),
        loop=True,
        loop_start=20.0,
        loop_length=8.0,
        tempo=120.0,
        signature_numerator=4,
        signature_denominator=4,
    )

    result = instance._get_selected_audio_context("loop")

    assert result["selection_start"] == 20.0
    assert result["selection_end"] == 28.0
    assert result["selection_source"] == "arrangement_loop"
    assert result["warp_markers"][1] == {"sample_time": 8.0, "beat_time": 16.0}


def test_selected_audio_context_requires_active_loop():
    clip = types.SimpleNamespace(is_audio_clip=True)
    track = types.SimpleNamespace(name="Vocal", arrangement_clips=[clip])
    instance = remote_script.BetterAbletonMCP.__new__(remote_script.BetterAbletonMCP)
    instance._song = types.SimpleNamespace(
        tracks=[track],
        view=types.SimpleNamespace(selected_track=track, detail_clip=clip),
        loop=False,
    )

    try:
        instance._get_selected_audio_context("loop")
    except ValueError as exc:
        assert "Cmd-L/Ctrl-L" in str(exc)
    else:
        raise AssertionError("Expected inactive Arrangement Loop to be rejected")


class GeneratedClip:
    def __init__(self, start_time, length, fail_notes=False):
        self.start_time = start_time
        self.end_time = start_time + length
        self.length = length
        self.name = ""
        self.color = 0
        self.notes = []
        self.fail_notes = fail_notes

    def get_all_notes_extended(self):
        return ()

    def add_new_notes(self, payload):
        if self.fail_notes:
            raise RuntimeError("simulated note failure")
        self.notes.extend(payload["notes"])


class GeneratedTrack:
    has_midi_input = True
    is_frozen = False

    def __init__(self, fail=False, fail_notes=False):
        self.name = "Existing Track"
        self.color = 77
        self.arrangement_clips = []
        self.clip_slots = []
        self.fail = fail
        self.fail_notes = fail_notes

    def create_midi_clip(self, start_time, length):
        if self.fail:
            raise RuntimeError("simulated Live failure")
        clip = GeneratedClip(start_time, length, fail_notes=self.fail_notes)
        self.arrangement_clips.append(clip)
        return clip

    def delete_clip(self, clip):
        self.arrangement_clips.remove(clip)


class GeneratedSong:
    def __init__(self, fail=False):
        self.tracks = []
        self.fail = fail
        self.undo_steps = []
        self.deleted = []

    def begin_undo_step(self):
        self.undo_steps.append("begin")

    def end_undo_step(self):
        self.undo_steps.append("end")

    def create_midi_track(self, _index):
        self.tracks.append(GeneratedTrack(fail=self.fail))

    def delete_track(self, index):
        self.deleted.append(index)
        del self.tracks[index]


def generated_params():
    return {
        "track_index": -1,
        "target_view": "arrangement",
        "destination_time": 24.0,
        "length": 4.0,
        "name": "Vocal Chords",
        "color": 123,
        "notes": [
            {"pitch": 60, "start_time": 0.0, "duration": 4.0, "velocity": 76}
        ],
    }


def test_generated_arrangement_clip_is_created_in_one_undo_step():
    instance = remote_script.BetterAbletonMCP.__new__(remote_script.BetterAbletonMCP)
    instance._song = GeneratedSong()

    result = instance._create_generated_midi_clip(generated_params())

    assert result["track_index"] == 0
    assert result["destination_time"] == 24.0
    assert instance._song.undo_steps == ["begin", "end"]
    assert instance._song.tracks[0].arrangement_clips[0].notes[0]["pitch"] == 60


def test_generated_track_is_rolled_back_after_clip_failure():
    instance = remote_script.BetterAbletonMCP.__new__(remote_script.BetterAbletonMCP)
    instance._song = GeneratedSong(fail=True)
    instance.log_message = lambda _message: None

    try:
        instance._create_generated_midi_clip(generated_params())
    except RuntimeError as exc:
        assert "simulated Live failure" in str(exc)
    else:
        raise AssertionError("Expected simulated clip creation to fail")

    assert instance._song.tracks == []
    assert instance._song.deleted == [0]
    assert instance._song.undo_steps == ["begin", "end"]


def test_existing_track_is_preserved_and_partial_clip_is_rolled_back():
    instance = remote_script.BetterAbletonMCP.__new__(remote_script.BetterAbletonMCP)
    song = GeneratedSong()
    track = GeneratedTrack(fail_notes=True)
    song.tracks.append(track)
    instance._song = song
    instance.log_message = lambda _message: None
    params = generated_params()
    params["track_index"] = 0

    try:
        instance._create_generated_midi_clip(params)
    except RuntimeError as exc:
        assert "simulated note failure" in str(exc)
    else:
        raise AssertionError("Expected simulated note insertion to fail")

    assert track.name == "Existing Track"
    assert track.color == 77
    assert track.arrangement_clips == []
    assert song.deleted == []
