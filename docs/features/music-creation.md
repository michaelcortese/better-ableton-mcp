# Harmony, generation & cleanup

Create new MIDI that fits your existing material. Analyze keys and chord progressions. Generate chords from audio. Clean up noisy MIDI conversions.

---

## Quickstart

```text
# Analyze harmony
"Analyze the harmony in tracks 2, 3, and 6. What key are we in?"

# Detect chords
"Detect the chord progression on track 2, one chord per bar."

# Generate a melody
"Create an 8-bar melody from tracks 2 and 3. Use seed 17."

# Generate chords from audio
"Make a chord progression that goes with the selected vocal clip."

# Clean converted MIDI
"Clean the converted melody on track 7 at strength 0.5."
```

---

## Choosing source material

Tools read MIDI from the tracks you specify. Audio clips are ignored — use `generate_chords_for_selected_audio` for audio. Muted notes are skipped.

| `clip_scope` | Reads from |
|---|---|
| `session` | Session View clips only |
| `arrangement` | Arrangement View clips only |
| `both` *(default)* | Both views |

!!! tip "Group Tracks"
    Selecting a Group Track automatically includes all its descendant tracks.

---

## Analyze harmony

### `analyze_track_harmony`

Infer the key, mode, and pitch-class emphasis from MIDI material.

| Parameter | Type | Default | Description |
|---|---|---|---|
| `track_indices` | `list[int]` | *(required)* | Source tracks |
| `clip_scope` | `string` | `"both"` | `session`, `arrangement`, or `both` |

**Example:** `{"track_indices": [2, 3, 6], "clip_scope": "both"}`

**Returns:**
```json
{
  "analysis": {
    "root": 0,
    "mode": "major",
    "name": "C major",
    "confidence": 1.0,
    "pitch_classes": {"C": 4.0, "E": 2.0, "G": 3.0}
  },
  "source_note_count": 3
}
```

The analyser tests all 7 diatonic modes (major, minor, dorian, phrygian, lydian, mixolydian, locrian) and picks the best fit. `confidence` is coverage — the fraction of weighted material inside the winning scale.

---

### `analyze_midi_progression`

Detect one chord per non-empty bar, with optional THIRI enrichment.

| Parameter | Type | Default | Description |
|---|---|---|---|
| `track_indices` | `list[int]` | *(required)* | Source tracks |
| `clip_scope` | `string` | `"both"` | View scope |
| `beats_per_bar` | `number` | `4.0` | Analysis window (0.25–32) |
| `theory_provider` | `string` | `"auto"` | `auto`, `local`, or `thiri` |

**Local detection** recognises 27 chord types: major, minor, dim, aug, sus2, sus4, 7, maj7, m7, m7b5, dim7, mMaj7, 7sus4, aug7, 6, m6, add9, 9, maj9, m9, 7b9, 7#9, 7#5, 11, m11, 13, maj13.

**THIRI enrichment** sends only detected chord symbols + key to `/v2/analyze` — no MIDI or audio. With `theory_provider="auto"`, a configured key enriches results; without one, it stays local. Response includes `analysis_provider` and optional `thiri_quota`.

---

### `reharmonize_chord_progression`

Send chord symbols to THIRI for alternative progressions. **Requires `THIRI_API_KEY`.**

| Parameter | Type | Default | Description |
|---|---|---|---|
| `progression` | `list[str]` | *(required)* | 1–32 chord symbols |
| `technique` | `string` | `"auto"` | Reharmonization technique |
| `key` | `string` | *(empty)* | Optional key context (`"C"`, `"F#m"`) |

Techniques: `auto`, `tritone_sub`, `ii_v_insertion`, `modal_interchange`, `diminished_passing`, `secondary_dominant`, `chain_of_dominants`, `coltrane_changes`, `backdoor`.

```json
{"progression": ["Cmaj7", "Am7", "Dm7", "G7"], "technique": "secondary_dominant", "key": "C"}
```

---

## Generate matching clips

### `generate_for_tracks`

Analyze source tracks, then create a melody or chord clip.

| Parameter | Type | Default | Description |
|---|---|---|---|
| `source_track_indices` | `list[int]` | *(required)* | Source MIDI tracks |
| `kind` | `string` | `"melody"` | `melody` or `chords` |
| `bars` | `int` | `4` | 1–64 bars (4 beats each) |
| `target_track_index` | `int` | `-1` | Existing MIDI track, or `-1` to create new |
| `target_clip_index` | `int` | `-1` | Empty slot, or `-1` for first empty |
| `clip_scope` | `string` | `"both"` | Source scope |
| `density` | `number` | `0.55` | Melody note probability (0.05–1.0) |
| `seed` | `int` | `0` | Melody random seed |

**Melody:** Half-beat positions, pitches C4–C6, constrained to the scale. Same seed = same result. Change seed for a variant.

**Chords:** One diatonic triad per bar at velocity 76. Major: I–V–vi–IV. Minor: i–VI–iv–v. Deterministic — no seed/density needed.

---

### `generate_chords_for_selected_audio`

Analyze a warped, monophonic Arrangement audio clip and create matching MIDI chords. No MIDI transcription is created — analysis goes directly from audio to pitch classes to chords.

[:fontawesome-solid-triangle-exclamation: Requires `pip install -e ".[audio]"` for librosa/soundfile](getting-started.md#generate-chords-from-selected-audio)

#### How to use

1. Click a warped, monophonic audio clip in Arrangement View
2. Ask: *"Make a chord progression that goes with the selected vocal clip."*
3. For a partial phrase: select it, press **Cmd-L** / **Ctrl-L** to enable Arrangement Loop, use `selection_mode="loop"`

| Parameter | Type | Default | Description |
|---|---|---|---|
| `bars` | `int` | `0` | `0` = follow clip duration; `1`–`64` = fixed bars |
| `selection_mode` | `string` | `"clip"` | `clip` = whole clip; `loop` = Arrangement Loop range |
| `target_track_index` | `int` | `-1` | Existing MIDI track, or `-1` to create |
| `target_view` | `string` | `"arrangement"` | `arrangement` or `session` |
| `seed` | `int` | `0` | Tiebreaker for equally-scored progressions |
| `minimum_pitch_confidence` | `number` | `0.65` | pYIN threshold (0.05–1.0) |
| `theory_provider` | `string` | `"auto"` | Voicing only: `auto`, `local`, or `thiri` |
| `voicing_style` | `string` | `"triad"` | THIRI voicing style |

#### Default behavior

- Analyzes the entire selected clip
- Creates a new MIDI track named `AI <key> Vocal Chords`
- Places the clip at the audio clip's Arrangement start
- One triad per bar, trimmed to exact clip end for partial bars
- Chords use MIDI pitches 48–67 at velocity 76

#### THIRI voicings

With `theory_provider="thiri"`, chord symbols + key are sent for voicing only. Audio stays local. Voicing styles: `rootless`, `bill_evans`, `shell`, `triad`, `pad`, `guide-tones`, `guide-tone-1`, `guide-tone-2`, `both-guide-tones`, `drop-2`, `drop-3`.

`auto` falls back to local triads with a `provider_warning` if THIRI fails.

#### Requirements

- Warp enabled, any mode except Re-Pitch
- At least 2 warp markers
- Monophonic source (lead vocal, solo instrument)
- Source file readable from MCP server machine
- Max 300 seconds of mapped audio per request

---

## Clean converted MIDI

Remove common artifacts from Ableton's Convert Melody/Harmony to MIDI.

### `preview_converted_midi_cleanup`

Inspect proposed removals without changing Live.

| Parameter | Type | Default | Description |
|---|---|---|---|
| `track_index` | `int` | *(required)* | Track to inspect |
| `mode` | `string` | `"auto"` | `auto`, `melody`, or `harmony` |
| `strength` | `number` | `0.55` | Cleanup strength (0.0–1.0) |
| `clip_scope` | `string` | `"both"` | View scope |

### `clean_converted_midi`

Same parameters, applies the cleanup. Grouped into one Undo step.

**Modes:**
- `melody` — treats each onset as monophonic, removes ghost notes
- `harmony` — preserves chord tones, skips monophonic pass
- `auto` — picks based on onset density (≥25% multi-note clusters → harmony)

!!! tip "Always preview first"
    Start around strength `0.55`. Lower is more conservative. Undo immediately if the result isn't right.

---

## Key detection & voice leading

The music engine analyses 7 diatonic modes and 27 chord types. Chord generation for audio uses smooth voice leading — each chord's voicing minimizes semitone movement from the previous chord. The `voice_leading_quality` field in responses reports movement stats and a `smooth` flag.

[:fontawesome-solid-code: See the `harmony.py` source for algorithm details.](https://github.com/michaelcortese/better-ableton-mcp/blob/main/src/better_ableton_mcp/harmony.py)