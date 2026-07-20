from ableton_organizer_mcp.organization import build_sort_plan, classify_track


def track(index, name, *, midi=True, devices=None):
    return {
        "index": index,
        "name": name,
        "color": 0,
        "is_midi_track": midi,
        "is_audio_track": not midi,
        "is_group": False,
        "group_name": "",
        "devices": devices or [],
        "session_clips": [],
        "arrangement_clips": [],
    }


def test_classification_uses_names_and_devices():
    assert classify_track(track(0, "Kick")) == "drums"
    assert classify_track(track(1, "MIDI 1", devices=[{"name": "Drum Rack"}])) == "drums"
    assert classify_track(track(2, "Sub 808")) == "bass"
    assert classify_track(track(3, "Lead Vox")) == "vocals"


def test_sort_is_idempotent():
    first = build_sort_plan([track(0, "Lead"), track(1, "Kick"), track(2, "Sub")])
    renamed = []
    for source, operation in zip([track(0, "Lead"), track(1, "Kick"), track(2, "Sub")], first["operations"]):
        source["name"] = operation["name"]
        renamed.append(source)
    second = build_sort_plan(renamed)
    assert [item["name"] for item in first["operations"]] == [item["name"] for item in second["operations"]]


def test_generic_clip_names_are_normalized():
    source = track(0, "Kick")
    source["session_clips"] = [{"index": 2, "name": "Clip 3", "color": 0}]
    operation = build_sort_plan([source])["operations"][0]
    assert operation["clips"][0]["name"] == "Kick - Scene 03"
