# API Reference

Structured documentation for every MCP tool exported by Better Ableton MCP.
See [Tool Index](tool-index.md) for a compact list, and
[Feature Guides](./features/) for narrative walkthroughs of grouped capabilities.

All tool calls require an active connection to Ableton Live with the
BetterAbletonMCP Remote Script loaded. Track and clip indices are zero-based.

---

## Session, tracks, and clips

### `get_session_info`

**Purpose:** Inspect the global Live Set state and metadata for every track.

**Parameters:**

| Name | Type | Default | Description |
| --- | --- | --- | --- |
| `user_prompt` | `str` | `""` | Original user prompt (telemetry only) |

**Response:** JSON object with set-level properties (tempo, track count, etc.)
and a `tracks` array.

**Example prompt:** *"What does my set look like right now?"*

**Notes:** This is the best first call when the current state of the set is
unknown. It is read-only and safe to call at any time.

---

### `get_track_info`

**Purpose:** Inspect one track, its Session clip slots, and its device chain.

**Parameters:**

| Name | Type | Default | Description |
| --- | --- | --- | --- |
| `track_index` | `int` | *(required)* | Zero-based track index |
| `user_prompt` | `str` | `""` | Original user prompt (telemetry only) |

**Response:** JSON object with track name, type, color, clip slots (with
`has_clip` flags), and device names.

**Example prompt:** *"Show me what's on track 3."*

**Notes:** Read-only. Validates that `track_index` refers to an existing track.

---

### `create_midi_track`

**Purpose:** Insert or append a new MIDI track.

**Parameters:**

| Name | Type | Default | Description |
| --- | --- | --- | --- |
| `index` | `int` | `-1` | Insertion position; `-1` appends to the end |
| `user_prompt` | `str` | `""` | Original user prompt (telemetry only) |

**Response:** Confirmation string with the new track name.

**Example prompt:** *"Create a new MIDI track at the end of my set."*

**Notes:** The track is created with Live's default name (e.g. `"3-MIDI"`).
Use `set_track_name` afterward for a custom name.

---

### `create_audio_track`

**Purpose:** Insert or append a new audio track.

**Parameters:**

| Name | Type | Default | Description |
| --- | --- | --- | --- |
| `index` | `int` | `-1` | Insertion position; `-1` appends to the end |

**Response:** Confirmation string with the new track name.

**Example prompt:** *"Add an audio track for recording vocals."*

**Notes:** Like `create_midi_track` but for audio tracks. No `user_prompt`
parameter.

---

### `create_return_track`

**Purpose:** Create and name a return track.

**Parameters:**

| Name | Type | Default | Description |
| --- | --- | --- | --- |
| `name` | `str` | `"Return"` | Human-readable return track name |

**Response:** Confirmation string with the return track name.

**Example prompt:** *"Create a reverb return track."*

**Notes:** Return tracks appear after the last audio track in the mixer.
Live sets support up to 12 return tracks.

---

### `set_track_name`

**Purpose:** Rename an existing track.

**Parameters:**

| Name | Type | Default | Description |
| --- | --- | --- | --- |
| `track_index` | `int` | *(required)* | Zero-based track index |
| `name` | `str` | *(required)* | New name |
| `user_prompt` | `str` | `""` | Original user prompt (telemetry only) |

**Response:** Confirmation string with the new name.

**Example prompt:** *"Rename track 2 to 'Lead Synth'."*

**Notes:** Modifies the Live Set. All track types (MIDI, audio, return, group)
can be renamed.

---

### `create_clip`

**Purpose:** Create an empty MIDI clip in a Session clip slot.

**Parameters:**

| Name | Type | Default | Description |
| --- | --- | --- | --- |
| `track_index` | `int` | *(required)* | Zero-based track index |
| `clip_index` | `int` | *(required)* | Zero-based clip-slot index |
| `length` | `float` | `4.0` | Clip length in beats |
| `user_prompt` | `str` | `""` | Original user prompt (telemetry only) |

**Response:** Confirmation string with the clip location and length.

**Example prompt:** *"Create an 8-bar clip in track 1, slot 0."*

**Notes:** The target slot must be empty. The track must be a MIDI track.
Use `add_notes_to_clip` to populate it.

---

### `create_audio_clip`

**Purpose:** Import an audio file into an empty Session clip slot.

**Parameters:**

| Name | Type | Default | Description |
| --- | --- | --- | --- |
| `track_index` | `int` | *(required)* | Zero-based track index |
| `clip_index` | `int` | *(required)* | Zero-based clip-slot index |
| `path` | `str` | *(required)* | Absolute path to a supported audio file (e.g. `.wav`) |
| `user_prompt` | `str` | `""` | Original user prompt (telemetry only) |

**Response:** Confirmation string with clip name and length in beats.

**Example prompt:** *"Import kick.wav into track 0, slot 1."*

**Notes:** Requires Ableton Live 12.0.5 or newer. The target track must be an
audio track and the slot must be empty. Supported formats depend on Live's
installed codecs (WAV, AIFF, MP3, FLAC, etc.).

---

### `add_notes_to_clip`

**Purpose:** Write MIDI note events into an existing Session clip.

**Parameters:**

| Name | Type | Default | Description |
| --- | --- | --- | --- |
| `track_index` | `int` | *(required)* | Zero-based track index |
| `clip_index` | `int` | *(required)* | Zero-based clip-slot index |
| `notes` | `List[Dict]` | *(required)* | Note event list (see below) |
| `user_prompt` | `str` | `""` | Original user prompt (telemetry only) |

Each note dictionary requires:

| Field | Type | Description |
| --- | --- | --- |
| `pitch` | `int` | MIDI note number (0–127) |
| `start_time` | `float` | Onset in beats from clip start |
| `duration` | `float` | Length in beats |
| `velocity` | `int` | Note-on velocity (0–127) |
| `mute` | `bool` | `false` to sound, `true` to mute |

**Response:** Confirmation string with note count.

**Example prompt:** *"Add a C major triad to the clip in track 0, slot 0."*

**Notes:** The clip must already exist (use `create_clip` first). Replaces
all notes previously in the clip unless the Remote Script merges events.

---

### `set_clip_name`

**Purpose:** Rename a Session clip.

**Parameters:**

| Name | Type | Default | Description |
| --- | --- | --- | --- |
| `track_index` | `int` | *(required)* | Zero-based track index |
| `clip_index` | `int` | *(required)* | Zero-based clip-slot index |
| `name` | `str` | *(required)* | New clip name |
| `user_prompt` | `str` | `""` | Original user prompt (telemetry only) |

**Response:** Confirmation string with the track, slot, and new name.

**Example prompt:** *"Call the clip on track 3, slot 0 'Verse Bass'."*

**Notes:** The clip must already exist. Clip names appear in Live's Session
view and the clip detail header.

---

## Playback, Browser, and Arrangement

### `set_tempo`

**Purpose:** Change the Live Set tempo.

**Parameters:**

| Name | Type | Default | Description |
| --- | --- | --- | --- |
| `tempo` | `float` | *(required)* | New tempo in BPM |
| `user_prompt` | `str` | `""` | Original user prompt (telemetry only) |

**Response:** Confirmation string with the new BPM value.

**Example prompt:** *"Set the tempo to 128 BPM."*

**Notes:** Live's tempo range is 20–999 BPM. The tempo change is reflected
immediately in the transport display.

---

### `fire_clip`

**Purpose:** Launch a Session clip (start playback).

**Parameters:**

| Name | Type | Default | Description |
| --- | --- | --- | --- |
| `track_index` | `int` | *(required)* | Zero-based track index |
| `clip_index` | `int` | *(required)* | Zero-based clip-slot index |
| `user_prompt` | `str` | `""` | Original user prompt (telemetry only) |

**Response:** Confirmation string.

**Example prompt:** *"Launch the clip in track 2, slot 0."*

**Notes:** The slot must contain a clip. Firing follows Live's global launch
quantization. Use `stop_clip` to stop it.

---

### `stop_clip`

**Purpose:** Stop a playing Session clip.

**Parameters:**

| Name | Type | Default | Description |
| --- | --- | --- | --- |
| `track_index` | `int` | *(required)* | Zero-based track index |
| `clip_index` | `int` | *(required)* | Zero-based clip-slot index |
| `user_prompt` | `str` | `""` | Original user prompt (telemetry only) |

**Response:** Confirmation string.

**Example prompt:** *"Stop the clip on track 2, slot 0."*

**Notes:** Stopping follows Live's global launch quantization. Has no effect
if the clip is not currently playing.

---

### `start_playback`

**Purpose:** Start Live's global transport.

**Parameters:**

| Name | Type | Default | Description |
| --- | --- | --- | --- |
| `user_prompt` | `str` | `""` | Original user prompt (telemetry only) |

**Response:** `"Started playback"`

**Example prompt:** *"Hit play."*

**Notes:** This starts the Arrangement transport. Session clips also respond
if the transport is running.

---

### `stop_playback`

**Purpose:** Stop Live's global transport.

**Parameters:**

| Name | Type | Default | Description |
| --- | --- | --- | --- |
| `user_prompt` | `str` | `""` | Original user prompt (telemetry only) |

**Response:** `"Stopped playback"`

**Example prompt:** *"Stop playback."*

**Notes:** This stops the Arrangement transport. Session clips stop unless
they are set to continue independently in Live's preferences.

---

### `get_browser_tree`

**Purpose:** Explore Live's Browser in a hierarchical tree.

**Parameters:**

| Name | Type | Default | Description |
| --- | --- | --- | --- |
| `category_type` | `str` | `"all"` | One of: `"all"`, `"instruments"`, `"sounds"`, `"drums"`, `"audio_effects"`, `"midi_effects"` |
| `user_prompt` | `str` | `""` | Original user prompt (telemetry only) |

**Response:** Formatted tree of browser folders with paths. Large folders
show `[...]` when truncated.

**Example prompt:** *"Show me what drum kits are available in the browser."*

**Notes:** Requires Ableton to be fully loaded. If the browser isn't ready,
the tool returns an error with an explanation.

---

### `get_browser_items_at_path`

**Purpose:** List loadable items and subfolders at a browser path.

**Parameters:**

| Name | Type | Default | Description |
| --- | --- | --- | --- |
| `path` | `str` | *(required)* | Path in `"category/folder/subfolder"` format |
| `user_prompt` | `str` | `""` | Original user prompt (telemetry only) |

**Response:** JSON object with `items` array. Each item includes `name`,
`uri`, `is_loadable`, and `is_folder`.

**Example prompt:** *"List the Bass presets under Synths → Instrument Rack."*

**Notes:** The path must start with a valid browser category. Use
`get_browser_tree` first to discover available paths.

---

### `load_instrument_or_effect`

**Purpose:** Load a Browser item onto a track by URI.

**Parameters:**

| Name | Type | Default | Description |
| --- | --- | --- | --- |
| `track_index` | `int` | *(required)* | Zero-based track index |
| `uri` | `str` | *(required)* | Browser item URI (e.g. `"query:Synths#..."`) |
| `user_prompt` | `str` | `""` | Original user prompt (telemetry only) |

**Response:** Confirmation string with the loaded device names.

**Example prompt:** *"Load the Bass → Sub Bass preset onto track 3."*

**Notes:** URIs come from `get_browser_items_at_path`. Both instruments
and audio/MIDI effects can be loaded. Loading an instrument replaces the
track's current instrument chain.

---

### `load_drum_kit`

**Purpose:** Load a Drum Rack, then load an available kit preset from a path.

**Parameters:**

| Name | Type | Default | Description |
| --- | --- | --- | --- |
| `track_index` | `int` | *(required)* | Zero-based track index |
| `rack_uri` | `str` | *(required)* | URI of a Drum Rack (e.g. `"Drums/Drum Rack"`) |
| `kit_path` | `str` | *(required)* | Browser path to a kit folder (e.g. `"drums/acoustic/kit1"`) |
| `user_prompt` | `str` | `""` | Original user prompt (telemetry only) |

**Response:** Confirmation string with the loaded kit name.

**Example prompt:** *"Load a 909 kit onto track 0."*

**Notes:** A two-step operation: loads the Drum Rack device, then loads the
first loadable kit item found at `kit_path`. Both steps must succeed.

---

### `switch_to_arrangement_view`

**Purpose:** Switch Live's main window to Arrangement View.

**Parameters:**

| Name | Type | Default | Description |
| --- | --- | --- | --- |
| `user_prompt` | `str` | `""` | Original user prompt (telemetry only) |

**Response:** `"Switched to Arrangement view"`

**Example prompt:** *"Show me the Arrangement."*

**Notes:** No parameters beyond telemetry. This is a UI convenience;
the underlying API calls are unaffected by the active view.

---

### `set_arrangement_time`

**Purpose:** Move the Arrangement playhead to a specific beat position.

**Parameters:**

| Name | Type | Default | Description |
| --- | --- | --- | --- |
| `time` | `float` | *(required)* | Beat position from arrangement start (e.g. `8.0` = bar 3 in 4/4) |
| `user_prompt` | `str` | `""` | Original user prompt (telemetry only) |

**Response:** Confirmation string with the new song time.

**Example prompt:** *"Jump to measure 17 in the arrangement."*

**Notes:** The `time` value is in beats, not bars. In a 4/4 set, multiply
bars by 4 to get the beat position.

---

### `get_arrangement_clips`

**Purpose:** List all clips placed in a track's Arrangement timeline.

**Parameters:**

| Name | Type | Default | Description |
| --- | --- | --- | --- |
| `track_index` | `int` | *(required)* | Zero-based track index |
| `user_prompt` | `str` | `""` | Original user prompt (telemetry only) |

**Response:** JSON object with an array of clips, each containing `name`,
`start_time`, `end_time`, `length`, and `type`.

**Example prompt:** *"What clips are in track 1's arrangement?"*

**Notes:** Read-only. Audio clips show type `"audio"`; MIDI clips show
type `"midi"`.

---

### `duplicate_to_arrangement`

**Purpose:** Copy a Session clip into the Arrangement timeline.

**Parameters:**

| Name | Type | Default | Description |
| --- | --- | --- | --- |
| `track_index` | `int` | *(required)* | Zero-based track index |
| `clip_index` | `int` | *(required)* | Zero-based Session clip-slot index |
| `destination_time` | `float` | *(required)* | Beat position in the arrangement (e.g. `0.0` for start) |
| `user_prompt` | `str` | `""` | Original user prompt (telemetry only) |

**Response:** Confirmation string with the clip and track names and placement.

**Example prompt:** *"Put my verse bass clip at bar 9 in the arrangement."*

**Notes:** Uses Live's `duplicate_clip_to_arrangement()` API. The clip is
placed on the same track. Live 11+ only.

---

## Organization

### `preview_session_sort`

**Purpose:** Build a deterministic organization plan without changing Live.

**Parameters:**

| Name | Type | Default | Description |
| --- | --- | --- | --- |
| `rename_tracks` | `bool` | `True` | Include track renaming in the plan |
| `recolor_tracks` | `bool` | `True` | Include track recoloring in the plan |
| `normalize_clips` | `bool` | `True` | Include clip name/color normalization |

**Response:** JSON object with `tracks_categorized`, `sorted_order`,
`operations`, and `summary` fields.

**Example prompt:** *"Preview how you would organize this set."*

**Notes:** Read-only safe preview. Classification considers track name,
parent group name, track type, and device names. The plan is deterministic:
running this twice returns the same result for the same set.

---

### `sort_session`

**Purpose:** Apply the organization plan as one undoable operation.

**Parameters:**

| Name | Type | Default | Description |
| --- | --- | --- | --- |
| `rename_tracks` | `bool` | `True` | Apply track renaming |
| `recolor_tracks` | `bool` | `True` | Apply track recoloring |
| `normalize_clips` | `bool` | `True` | Apply clip name/color normalization |

**Response:** JSON with `status`, `changed` (operations applied), and
`categories` summary.

**Example prompt:** *"Sort this set: normalize the names and colors of tracks and clips."*

**Notes:** Idempotent — running it repeatedly does not stack category
prefixes. All changes are grouped into a single Ableton Undo step. Safe
to run on any Live Set.

---

## Harmony, generation, and cleanup

### `analyze_track_harmony`

**Purpose:** Infer the key and pitch-class profile of MIDI tracks.

**Parameters:**

| Name | Type | Default | Description |
| --- | --- | --- | --- |
| `track_indices` | `List[int]` | *(required)* | Zero-based track indices to analyze |
| `clip_scope` | `str` | `"both"` | `"session"`, `"arrangement"`, or `"both"` |

**Response:** JSON object with `analysis` (key name, mode, confidence,
pitch-class weight) and `source_note_count`.

**Example prompt:** *"Analyze the harmony in tracks 2, 3, and 6."*

**Notes:** Audio-only tracks are ignored. Uses a local algorithm; no
external API calls. Works on any number of MIDI tracks simultaneously.
Group tracks include all descendant MIDI notes.

---

### `analyze_midi_progression`

**Purpose:** Detect bar-level chords in MIDI clips and optionally enrich with
THIRI theory data.

**Parameters:**

| Name | Type | Default | Description |
| --- | --- | --- | --- |
| `track_indices` | `List[int]` | *(required)* | Zero-based MIDI track indices |
| `clip_scope` | `str` | `"both"` | `"session"`, `"arrangement"`, or `"both"` |
| `beats_per_bar` | `float` | `4.0` | Beats per analysis window (0.25–32) |
| `theory_provider` | `str` | `"auto"` | `"auto"`, `"local"`, or `"thiri"` |

**Response:** JSON with `key`, `beats_per_bar`, `analysis_provider`, and
`progression` array (one chord per non-empty bar with `symbol`, `bar`,
and optional `theory` enrichment).

**Example prompt:** *"Detect the chord progression in MIDI track 2, one chord per four-beat bar."*

**Notes:** Local analysis is always run. With `theory_provider="auto"` or
`"thiri"`, chord symbols and inferred key are sent to the THIRI REST API
for enrichment; note events, track names, and clip names are not sent.
Capped at 20,000 notes across all source tracks.

---

### `reharmonize_chord_progression`

**Purpose:** Ask THIRI for alternative chord-symbol progressions using a
selected reharmonization technique.

**Parameters:**

| Name | Type | Default | Description |
| --- | --- | --- | --- |
| `progression` | `List[str]` | *(required)* | Chord symbols (1–32 entries, e.g. `["C", "Am", "F", "G"]`) |
| `technique` | `str` | `"auto"` | Reharmonization technique (see below) |
| `key` | `str` | `""` | Optional key context (e.g. `"C major"`) |

Valid techniques: `"auto"`, `"tritone_sub"`, `"ii_v_insertion"`,
`"modal_interchange"`, `"diminished_passing"`, `"secondary_dominant"`,
`"chain_of_dominants"`, `"coltrane_changes"`, `"backdoor"`.

**Response:** JSON with `analysis_provider`, reharmonized progression,
and optional `thiri_quota`.

**Example prompt:** *"Reharmonize C, Am, F, G using modal interchange."*

**Notes:** Requires a valid THIRI API key in the `THIRI_API_KEY`
environment variable. Returns deterministic results: the same input always
yields the same suggestions from THIRI.

---

### `generate_for_tracks`

**Purpose:** Create a melody or chord clip that fits specified source tracks.

**Parameters:**

| Name | Type | Default | Description |
| --- | --- | --- | --- |
| `source_track_indices` | `List[int]` | *(required)* | Zero-based MIDI track indices to learn from |
| `kind` | `str` | `"melody"` | `"melody"` or `"chords"` |
| `bars` | `int` | `4` | Output clip length in bars (1–64) |
| `target_track_index` | `int` | `-1` | Destination; `-1` creates a new MIDI track |
| `target_clip_index` | `int` | `-1` | Destination slot; `-1` uses first empty Session slot |
| `clip_scope` | `str` | `"both"` | `"session"`, `"arrangement"`, or `"both"` |
| `density` | `float` | `0.55` | Note density (0.05–1.0; higher = busier) |
| `seed` | `int` | `0` | RNG seed for repeatable variants |

**Response:** JSON with `status`, `track_index`, `clip_index`, `clip_name`,
`analysis` (detected key), `note_count`, and `seed`.

**Example prompt:** *"Create an 8-bar melody that goes with tracks 2 and 3; use seed 17."*

**Notes:** Source tracks are analyzed for key and weighted pitch classes.
A new MIDI track is automatically created when `target_track_index` is `-1`;
it is named and colored as a music track. Group tracks expand to all
descendant notes. Requires at least one MIDI note in the source tracks.

---

### `generate_chords_for_selected_audio`

**Purpose:** Analyze a monophonic Arrangement audio clip directly and create
a matching MIDI chord progression.

**Parameters:**

| Name | Type | Default | Description |
| --- | --- | --- | --- |
| `bars` | `int` | `0` | Output length; `0` = auto-fill to match selection |
| `selection_mode` | `str` | `"clip"` | `"clip"` for whole clip, `"loop"` for Arrangement Loop |
| `target_track_index` | `int` | `-1` | Destination; `-1` creates a new MIDI track |
| `target_view` | `str` | `"arrangement"` | `"arrangement"` or `"session"` |
| `seed` | `int` | `0` | RNG seed for repeatable variants |
| `minimum_pitch_confidence` | `float` | `0.65` | Pitch confidence floor (0.05–1.0) |
| `theory_provider` | `str` | `"auto"` | `"auto"`, `"local"`, or `"thiri"` |
| `voicing_style` | `str` | `"triad"` | THIRI voicing style (see below) |

Valid voicing styles: `"triad"`, `"seventh"`, `"drop2"`, `"drop3"`,
`"spread"`, `"close"`.

**Response:** JSON with `status`, selection metadata, key analysis,
`theory_provider`, `voicing_style`, per-bar `chords` and `degrees`,
and `length_beats`.

**Example prompt:** *"Make a chord progression that goes with the selected
vocal clip."*

**Notes:** The selected audio must be monophonic, warped (any Warp mode
except Re-Pitch), and click-selected in Arrangement View so it appears in
Detail View. Audio stays local: pitch detection and chord selection run
on the MCP server; no intermediate MIDI transcription is created. With
`theory_provider="auto"`, a configured THIRI key is used only for voicing;
raw audio, track names, and clip names are never sent. Analysis is limited
to 300 seconds of source audio. Use `selection_mode="loop"` and set
Live's Arrangement Loop (**Cmd-L**/**Ctrl-L**) to analyze a phrase.

---

### `preview_converted_midi_cleanup`

**Purpose:** Analyze Ableton's Convert Melody or Harmony to MIDI output and
report likely artifacts without changing any notes.

**Parameters:**

| Name | Type | Default | Description |
| --- | --- | --- | --- |
| `track_index` | `int` | *(required)* | Zero-based track index to analyze |
| `mode` | `str` | `"auto"` | `"auto"`, `"melody"`, or `"harmony"` |
| `strength` | `float` | `0.55` | Cleanup aggressiveness (0.0–1.0) |
| `clip_scope` | `str` | `"both"` | `"session"`, `"arrangement"`, or `"both"` |

**Response:** JSON with `stats`, per-clip `detected_mode`, and
`removed_preview` (up to 20 sample notes with removal reasons).

**Example prompt:** *"Preview cleanup of the converted melody on track 7
at strength 0.5."*

**Notes:** Read-only preview. The cleaner targets: very short isolated blips,
weak rare pitches, implausible register outliers, overlapping same-pitch
fragments, and (in melody mode) extra simultaneous pitches. Start around
strength `0.55`; lower values are more conservative. Capped at 20,000 notes.

---

### `clean_converted_midi`

**Purpose:** Remove audio-to-MIDI conversion artifacts from clips on one track
in a single Ableton Undo step.

**Parameters:**

| Name | Type | Default | Description |
| --- | --- | --- | --- |
| `track_index` | `int` | *(required)* | Zero-based track index to clean |
| `mode` | `str` | `"auto"` | `"auto"`, `"melody"`, or `"harmony"` |
| `strength` | `float` | `0.55` | Cleanup aggressiveness (0.0–1.0) |
| `clip_scope` | `str` | `"both"` | `"session"`, `"arrangement"`, or `"both"` |

**Response:** JSON with `status`, `applied` (operations applied), `stats`,
and per-clip cleanup report.

**Example prompt:** *"Clean the converted harmony on track 4, preserving chords."*

**Notes:** Uses the same artifact detection as `preview_converted_midi_cleanup`.
Harmony mode preserves polyphony; melody mode assumes monophonic lines.
`"auto"` chooses based on onset density. Capped at 20,000 notes; if the
track exceeds this, cleanup is refused. Always preview first when working
with important source material.