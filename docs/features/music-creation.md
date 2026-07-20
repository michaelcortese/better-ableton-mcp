# Harmony, MIDI generation, and converted-MIDI cleanup

Ableton Organizer MCP can analyze the MIDI already in a Live Set, create a new
melody or chord clip that fits it, and clean common artifacts from Ableton's
Convert Melody/Harmony to MIDI results. These features run locally: the
"AI" label on generated clips is a naming convention, not a call to a hosted
model or music service.

Track and clip indices are zero-based. Use the session-inspection tools first if
you do not know the indices in the current Set.

## Choosing source material

Harmony analysis and generation read MIDI notes from the tracks supplied in
`track_indices` or `source_track_indices`. Audio clips are ignored; use Ableton's
audio-to-MIDI conversion first if audio is the only source. Muted MIDI notes are
also ignored for key inference.

`clip_scope` controls where the server looks:

| Value | Material included |
| --- | --- |
| `session` | MIDI clips in Session View |
| `arrangement` | MIDI clips in Arrangement View |
| `both` | Both views (the default) |

Selecting a Group Track automatically expands the selection to all nested
descendant tracks. An empty source-track list is interpreted by the Remote
Script as all tracks, although passing an explicit list is safer and makes the
result easier to reproduce.

The Remote Script reads at most 4,096 notes for harmony analysis and generation.
If a selection is larger, notes are taken in track and clip order until the
limit is reached.

## Analyze harmony

### `analyze_track_harmony`

Infers one major or natural-minor key from selected MIDI material and returns a
duration-weighted pitch-class profile.

| Parameter | Type | Default | Description |
| --- | --- | --- | --- |
| `track_indices` | list of integers | required | Source tracks; a Group Track includes its descendants. |
| `clip_scope` | string | `both` | `session`, `arrangement`, or `both`. |

Example request:

> Analyze the harmony in tracks 2, 3, and 6, using both Session and Arrangement clips.

Equivalent arguments:

```json
{
  "track_indices": [2, 3, 6],
  "clip_scope": "both"
}
```

A response has this shape:

```json
{
  "analysis": {
    "root": 0,
    "mode": "major",
    "name": "C major",
    "confidence": 1.0,
    "pitch_classes": {
      "C": 4.0,
      "E": 2.0,
      "G": 3.0
    }
  },
  "source_note_count": 3
}
```

The analyzer weights each pitch class by note duration (with a minimum weight
of 0.125 beats), then scores all 24 major/minor candidates by in-scale coverage
plus smaller tonic and dominant bonuses. `confidence` is the fraction of the
weighted material inside the winning scale. It is coverage, not a statistical
probability, and relative modes or harmonically ambiguous loops can produce a
plausible but musically debatable answer. Only major and natural minor are
considered; modes, harmonic minor, melodic minor, chromatic key changes, and
chord labels are not detected.

With no notes, the underlying analyzer's neutral fallback is C minor with
`confidence: 0.0`. Generation rejects an empty source instead of using that
fallback.

## Generate a matching clip

### `generate_for_tracks`

Analyzes source tracks and creates either a melody or one-bar-per-chord
progression in a Session clip.

| Parameter | Type | Default | Description |
| --- | --- | --- | --- |
| `source_track_indices` | list of integers | required | MIDI sources used for key and pitch-class weighting. |
| `kind` | string | `melody` | `melody` or `chords`. |
| `bars` | integer | `4` | Length from 1 through 64 bars. Each bar is currently fixed at four beats. |
| `target_track_index` | integer | `-1` | Existing MIDI track, or `-1` to append and name a new MIDI track. |
| `target_clip_index` | integer | `-1` | Empty Session slot, or `-1` for the first empty slot. |
| `clip_scope` | string | `both` | Source scope: `session`, `arrangement`, or `both`. |
| `density` | number | `0.55` | Melody event probability from `0.05` through `1.0`; ignored for chords. |
| `seed` | integer | `0` | Melody random seed; ignored for chords. |

Example requests:

> Create an 8-bar melody for tracks 2 and 3 on a new track. Use density 0.65 and seed 17.

```json
{
  "source_track_indices": [2, 3],
  "kind": "melody",
  "bars": 8,
  "target_track_index": -1,
  "target_clip_index": -1,
  "clip_scope": "both",
  "density": 0.65,
  "seed": 17
}
```

> Put four bars of matching chords in empty Session slot 5 on MIDI track 8.

```json
{
  "source_track_indices": [2, 3],
  "kind": "chords",
  "bars": 4,
  "target_track_index": 8,
  "target_clip_index": 5
}
```

The response identifies the created track and slot, inferred key, note count,
clip name, and seed. New tracks and all generated clips are named
`AI <key> Melody` or `AI <key> Chords`; the target track is colored with the
organizer's `music` color. An existing target track is not renamed. No
instrument is loaded, so a new track may need an instrument before it makes
sound.

Generation always creates a **Session View** clip of `bars * 4` beats. The
target must be a MIDI track and the Session slot must be empty. `-1` chooses the
first empty slot, not a new scene; the operation fails if the track has no empty
slots. Arrangement clips may inform the harmony but cannot be the generation
target.

### Melody behavior and repeatability

Melodies use half-beat candidate positions and pitches from MIDI 60 through 84
(C4 through C6 in the common convention), constrained to the inferred scale.
Source pitch classes with longer total duration receive more weight, while a
continuity bias favors pitches near the previous generated note. Integer beats
are more likely than offbeats and use velocity 92 rather than 78. Durations are
0.5 or 1 beat.

The same source material, arguments, and seed produce the same note list with
the same implementation. Change `seed` for another repeatable variant.
`density` is probabilistic rather than an exact notes-per-bar control, and the
chance is capped at 95 percent. One-beat notes can overlap a note generated at
the next half-beat, so the result is not guaranteed to be strictly monophonic.

### Chord behavior and repeatability

Chord generation is fully deterministic and does not use `seed` or `density`.
It writes one diatonic triad per four-beat bar at velocity 76 in a compact lower
register. Major uses a repeating I–V–vi–IV pattern; minor uses i–VI–iv–v. A
four-bar request therefore creates 12 notes, and longer requests repeat the
progression.

Generation is algorithmic and intentionally small in scope. It does not inspect
rhythm, tempo, meter, chord changes, clip boundaries, groove, or Arrangement
position when composing. Audition and edit the result as a starting point.

## Clean Ableton audio-to-MIDI conversions

The cleaner targets common artifacts from Ableton's Convert Melody to MIDI and
Convert Harmony to MIDI commands. It operates on every MIDI clip on one track
within the selected scope. Preview first for valuable material.

### `preview_converted_midi_cleanup`

Runs the complete analysis without changing Live.

| Parameter | Type | Default | Description |
| --- | --- | --- | --- |
| `track_index` | integer | required | Track whose converted MIDI clips should be inspected. |
| `mode` | string | `auto` | `auto`, `melody`, or `harmony`. |
| `strength` | number | `0.55` | Cleanup strength from `0.0` through `1.0`. |
| `clip_scope` | string | `both` | `session`, `arrangement`, or `both`. |

Example:

> Preview cleanup of the converted melody on track 7 at strength 0.5, but only in Session View.

```json
{
  "track_index": 7,
  "mode": "melody",
  "strength": 0.5,
  "clip_scope": "session"
}
```

The JSON report includes totals and a per-clip address (`track_index`, `view`,
and `clip_index`), detected mode, before/after counts, merged-fragment count,
duration thresholds, and removal-reason counts. `removed_preview` contains at
most the first 20 proposed removals per clip. Merge details are summarized as a
count rather than listed in the public report.

### `clean_converted_midi`

Accepts the same parameters, runs the same analysis, then replaces the notes in
all matching clips. Its response adds `status: "cleaned"` and an `applied`
summary listing each changed clip and final note count.

Example:

> Clean converted harmony on track 4 at strength 0.4, preserving chords in both views.

```json
{
  "track_index": 4,
  "mode": "harmony",
  "strength": 0.4,
  "clip_scope": "both"
}
```

The Remote Script groups replacement of all selected clips into one Ableton
Undo step when the installed Live API provides undo grouping. Undo immediately
if the musical result is not what you intended.

### Modes

- `melody` treats each onset as monophonic. When notes begin within 0.045 beats
  of one another, it retains the candidate favored by duration, velocity, and
  continuity with the previous pitch, and reports the others as
  `simultaneous_melody_artifact`.
- `harmony` preserves simultaneous chord tones and skips that monophonic pass.
- `auto` chooses independently for each clip. It selects harmony when at least
  25 percent of onset clusters contain multiple notes, or at least 10 percent
  contain three or more notes; otherwise it selects melody.

Force `harmony` for arpeggios with intentional overlaps or sparse chords that
auto-detection might call melodic. Force `melody` only when simultaneous notes
really are conversion ghosts.

### What the cleaner changes

Before scoring, notes are normalized to MIDI pitch 0–127, velocity 1–127, and a
minimum duration of 0.001 beats. The cleaner derives its thresholds from each
clip's median duration, velocity, pitch, and pitch spread. It removes a note
conservatively when multiple signals agree, using these report reason codes:

| Reason | Meaning |
| --- | --- |
| `short_artifact` | An unusually short note also looks weak, isolated, rare, or out of range. |
| `range_outlier` | A register outlier is also short or weak. |
| `weak_rare_pitch` | A weak, short note has little pitch-class support in the clip. |
| `isolated_blip` | A unique short note has no nearby pitch neighbor. |
| `simultaneous_melody_artifact` | Melody mode discarded an extra note at the same onset. |

Higher `strength` raises short/weak/rare thresholds, narrows the accepted pitch
range, gives pitch continuity more influence in melody mode, and permits wider
same-pitch fragment gaps to merge. Start at the default `0.55`; lower it when
the conversion contains intentional grace notes, wide leaps, quiet notes, or
chromatic color.

After removal, overlapping notes of the same pitch are always merged. A tiny
same-pitch fragment (one side no longer than 0.35 beats) is also merged across a
gap of 0.015 beats at strength 0, increasing to 0.07 beats at strength 1. The
merged note spans the full combined interval and keeps the higher velocity.
This can combine intentional repeated or layered same-pitch voices.

Muted notes bypass the initial artifact-removal tests, but in melody mode they
still participate in simultaneous-onset selection. Cleanup preserves only
pitch, start time, duration, velocity, and mute state. Because it rewrites the
whole clip, per-note expression available in newer Live versions—such as note
probability, velocity deviation, release velocity, and MPE data—is not retained.

Cleanup reads at most 20,000 notes across the selected track and scope. Do not
apply it to a selection near or above that size: the current public report does
not expose the Remote Script's truncation flag, and rewriting a partially read
clip could discard notes beyond the limit. Split or narrow the scope first.

## Practical workflow

1. Run `analyze_track_harmony` to verify that the selected sources imply the
   key you expect.
2. Call `generate_for_tracks` with an explicit source list and seed. Audition
   the generated Session clip and edit it as needed.
3. For audio-to-MIDI results, call `preview_converted_midi_cleanup` with the
   correct mode and a conservative strength.
4. Review every clip's before/after count and reason summary, then call
   `clean_converted_midi` with the same arguments. Use Ableton Undo if needed.

## Implementation references

- MCP tool validation and Live operations:
  [`src/ableton_organizer_mcp/server.py`](https://github.com/michaelcortese/ableton-organizer-mcp/blob/main/src/ableton_organizer_mcp/server.py)
- Key inference and deterministic generation:
  [`src/ableton_organizer_mcp/harmony.py`](https://github.com/michaelcortese/ableton-organizer-mcp/blob/main/src/ableton_organizer_mcp/harmony.py)
- Converted-MIDI detection and cleanup:
  [`src/ableton_organizer_mcp/midi_cleanup.py`](https://github.com/michaelcortese/ableton-organizer-mcp/blob/main/src/ableton_organizer_mcp/midi_cleanup.py)
- Live clip reading and replacement:
  [`AbletonOrganizer_Remote_Script/__init__.py`](https://github.com/michaelcortese/ableton-organizer-mcp/blob/main/AbletonOrganizer_Remote_Script/__init__.py)
- Behavior covered by tests:
  [`tests/test_harmony.py`](https://github.com/michaelcortese/ableton-organizer-mcp/blob/main/tests/test_harmony.py)
  and
  [`tests/test_midi_cleanup.py`](https://github.com/michaelcortese/ableton-organizer-mcp/blob/main/tests/test_midi_cleanup.py)
