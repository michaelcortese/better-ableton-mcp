# Live control

These tools control Ableton Live directly: inspect your set, manage tracks and clips, browse and load devices, control transport, and build arrangements.

!!! info "All indices are zero-based"
    Track 0 is the first track. Slot 0 is the first Session clip slot. Inspect the set first when you don't know the indices.

---

## Quickstart patterns

```text
# See everything
"Inspect this Live set."

# Create, name, and populate a track
"Create a MIDI track at the end. Name it 'Lead'. Create an 8-bar clip
in slot 0. Add a C major triad."

# Browse and load
"Browse the Instruments category. Load the Analog Bass preset onto track 3."

# Build an arrangement
"Copy the session clip in track 5, slot 1 to arrangement beat 32."
```

---

## Inspection

### `get_session_info`

Read the current set's global state: tempo, time signature, track count, transport state, master volume.

```json
{}
```

### `get_track_info`

Inspect one track: name, type, mute/solo/arm, devices, every Session clip slot.

| Parameter | Type | Description |
|---|---|---|
| `track_index` | int | Zero-based track index |

```json
{"track_index": 2}
```

---

## Track management

### `create_midi_track` · `create_audio_track`

Insert or append a new track.

| Parameter | Type | Default | Description |
|---|---|---|---|
| `index` | int | `-1` | Insert position; `-1` appends |

```json
{"index": -1}
```

### `create_return_track`

Add a named return track. Returns appear after the last audio track.

| Parameter | Type | Default | Description |
|---|---|---|---|
| `name` | string | `"Return"` | Return track name |

```json
{"name": "Long Reverb"}
```

### `set_track_name`

Rename any normal track.

| Parameter | Type | Description |
|---|---|---|
| `track_index` | int | Zero-based track index |
| `name` | string | New name |

```json
{"track_index": 0, "name": "Lead Synth"}
```

---

## Session clips

### `create_clip`

Make an empty MIDI clip in a Session slot.

| Parameter | Type | Default | Description |
|---|---|---|---|
| `track_index` | int | *(required)* | MIDI track index |
| `clip_index` | int | *(required)* | Session slot index |
| `length` | float | `4.0` | Clip length in beats |

```json
{"track_index": 0, "clip_index": 0, "length": 8.0}
```

### `create_audio_clip`

Import audio into an empty Session slot. **Requires Live 12.0.5+.**

| Parameter | Type | Description |
|---|---|---|
| `track_index` | int | Audio track index |
| `clip_index` | int | Empty slot index |
| `path` | string | Absolute path to audio file |

```json
{"track_index": 1, "clip_index": 0, "path": "C:\\Samples\\kick.wav"}
```

### `add_notes_to_clip`

Write MIDI notes into an existing clip.

| Parameter | Type | Description |
|---|---|---|
| `track_index` | int | Track index |
| `clip_index` | int | Session slot index |
| `notes` | array | Note objects |

Each note: `{"pitch": 60, "start_time": 0.0, "duration": 1.0, "velocity": 96, "mute": false}`

```json
{
  "track_index": 0,
  "clip_index": 0,
  "notes": [
    {"pitch": 60, "start_time": 0.0, "duration": 1.0, "velocity": 96, "mute": false}
  ]
}
```

### `set_clip_name`

Rename a Session clip.

| Parameter | Type | Description |
|---|---|---|
| `track_index` | int | Track index |
| `clip_index` | int | Session slot index |
| `name` | string | New clip name |

---

## Transport

### `set_tempo`

Set BPM (20–999).

```json
{"tempo": 128.0}
```

### `fire_clip` · `stop_clip`

Launch or stop a Session clip.

```json
{"track_index": 2, "clip_index": 3}
```

Follows Live's global launch quantization.

### `start_playback` · `stop_playback`

Control the global transport. No parameters.

```json
{}
```

---

## Browser & devices

### `get_browser_tree`

List browser root categories.

| Parameter | Type | Default | Description |
|---|---|---|---|
| `category_type` | string | `"all"` | `all`, `instruments`, `sounds`, `drums`, `audio_effects`, `midi_effects` |

```json
{"category_type": "instruments"}
```

### `get_browser_items_at_path`

List items in a browser folder. Returns `name`, `uri`, `is_loadable`, `is_folder`.

| Parameter | Type | Description |
|---|---|---|
| `path` | string | Slash-separated path starting with a root category |

```json
{"path": "instruments/Analog"}
```

### `load_instrument_or_effect`

Load by URI from `get_browser_items_at_path`.

| Parameter | Type | Description |
|---|---|---|
| `track_index` | int | Target track |
| `uri` | string | Exact browser URI |

```json
{"track_index": 0, "uri": "query:Synths#Instrument%20Rack:Bass:FileId_5116"}
```

### `load_drum_kit`

Load a Drum Rack, then the first loadable kit at a path.

| Parameter | Type | Description |
|---|---|---|
| `track_index` | int | MIDI track |
| `rack_uri` | string | Drum Rack URI |
| `kit_path` | string | Browser folder containing kits |

```json
{"track_index": 0, "rack_uri": "Drums/Drum Rack", "kit_path": "drums/Acoustic"}
```

---

## Arrangement View

### `switch_to_arrangement_view`

Show Arrangement View. No parameters.

### `set_arrangement_time`

Move playhead to a beat position.

```json
{"time": 16.0}
```

### `get_arrangement_clips`

List all Arrangement clips on a track.

```json
{"track_index": 0}
```

### `duplicate_to_arrangement`

Copy a Session clip to the Arrangement timeline.

| Parameter | Type | Description |
|---|---|---|
| `track_index` | int | Source track |
| `clip_index` | int | Session slot |
| `destination_time` | float | Beat position |

```json
{"track_index": 0, "clip_index": 0, "destination_time": 32.0}
```

---

## Full workflows

**Create and play a MIDI idea:**
```
create_midi_track → set_track_name → create_clip → add_notes_to_clip → fire_clip
```

**Build an arrangement:**
```
get_track_info → duplicate_to_arrangement (repeat) → get_arrangement_clips → switch_to_arrangement_view
```

**Load a device safely:**
```
get_browser_tree → get_browser_items_at_path → load_instrument_or_effect
```