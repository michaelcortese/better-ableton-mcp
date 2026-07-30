# Tool index

All 32 MCP tools at a glance. Click a tool name to jump to its full API reference.

## :material-magnify: Session & tracks

| Tool | Quick description |
|---|---|
| [`get_session_info`](api-reference.md#get_session_info) | See every track, tempo, and transport state at once |
| [`get_track_info`](api-reference.md#get_track_info) | Inspect one track: clip slots, devices, state |
| [`create_midi_track`](api-reference.md#create_midi_track) | Add a new MIDI track |
| [`create_audio_track`](api-reference.md#create_audio_track) | Add a new audio track |
| [`create_return_track`](api-reference.md#create_return_track) | Add a named return track |
| [`set_track_name`](api-reference.md#set_track_name) | Rename a track |
| [`create_clip`](api-reference.md#create_clip) | Create an empty Session MIDI clip |
| [`create_audio_clip`](api-reference.md#create_audio_clip) | Import audio into a Session slot (Live 12.0.5+) |
| [`add_notes_to_clip`](api-reference.md#add_notes_to_clip) | Write MIDI notes into a clip |
| [`set_clip_name`](api-reference.md#set_clip_name) | Rename a Session clip |

## :material-play-circle: Playback & transport

| Tool | Quick description |
|---|---|
| [`set_tempo`](api-reference.md#set_tempo) | Change the BPM |
| [`fire_clip`](api-reference.md#fire_clip) | Launch a Session clip |
| [`stop_clip`](api-reference.md#stop_clip) | Stop a Session clip |
| [`start_playback`](api-reference.md#start_playback) | Start the transport |
| [`stop_playback`](api-reference.md#stop_playback) | Stop the transport |

## :material-folder-open: Browser & devices

| Tool | Quick description |
|---|---|
| [`get_browser_tree`](api-reference.md#get_browser_tree) | Explore browser categories |
| [`get_browser_items_at_path`](api-reference.md#get_browser_items_at_path) | List items in a browser folder |
| [`load_instrument_or_effect`](api-reference.md#load_instrument_or_effect) | Load by URI |
| [`load_drum_kit`](api-reference.md#load_drum_kit) | Load rack + first loadable kit |

## :material-view-agenda: Arrangement View

| Tool | Quick description |
|---|---|
| [`switch_to_arrangement_view`](api-reference.md#switch_to_arrangement_view) | Show Arrangement View |
| [`set_arrangement_time`](api-reference.md#set_arrangement_time) | Move playhead to beat |
| [`get_arrangement_clips`](api-reference.md#get_arrangement_clips) | List a track's Arrangement clips |
| [`duplicate_to_arrangement`](api-reference.md#duplicate_to_arrangement) | Copy Session clip to Arrangement |

## :material-palette-swatch: Organization

| Tool | Quick description |
|---|---|
| [`preview_session_sort`](api-reference.md#preview_session_sort) | Plan without changing Live |
| [`sort_session`](api-reference.md#sort_session) | Apply the plan (one undoable step) |

## :material-music-note: Harmony & generation

| Tool | Quick description |
|---|---|
| [`analyze_track_harmony`](api-reference.md#analyze_track_harmony) | Infer key + pitch-class weights from MIDI |
| [`analyze_midi_progression`](api-reference.md#analyze_midi_progression) | Detect chords per bar (local + optional THIRI) |
| [`reharmonize_chord_progression`](api-reference.md#reharmonize_chord_progression) | THIRI reharmonization (requires key) |
| [`generate_for_tracks`](api-reference.md#generate_for_tracks) | Create melody or chords from source tracks |
| [`generate_chords_for_selected_audio`](api-reference.md#generate_chords_for_selected_audio) | Chords from vocal audio |
| [`preview_converted_midi_cleanup`](api-reference.md#preview_converted_midi_cleanup) | Inspect conversion artifacts |
| [`clean_converted_midi`](api-reference.md#clean_converted_midi) | Remove artifacts (one undo step) |

See the [API Reference](api-reference.md) for full parameters and response details.