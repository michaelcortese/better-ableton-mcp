# Ableton sessions, organized by conversation

Better Ableton MCP lets an MCP-compatible assistant inspect and control Ableton Live, tidy a set in one undoable operation, analyze existing MIDI, and create new musical material that fits it.

[Get started](getting-started.md){ .md-button .md-button--primary }
[Example conversations](examples.md){ .md-button }
[Browse all 30 tools](tool-index.md){ .md-button }

## What makes it useful

### Control Live

Inspect sessions and tracks, create tracks and clips, add notes, browse and load devices, control playback, and move material into Arrangement View.

### Organize safely

Preview a deterministic sort, then normalize names and colors across tracks and clips in a single Ableton Undo step. Repeated runs do not stack prefixes.

### Write in context

Infer key and pitch-class emphasis from selected Session or Arrangement clips, then generate repeatable melody or chord ideas from that material.

### Harmonize selected vocals

Mark a warped, monophonic Arrangement phrase with Live's Loop and create a
meter-aware chord progression from locally detected pitches.

### Clean converted MIDI

Preview and remove common audio-to-MIDI conversion artifacts while respecting the different needs of monophonic melodies and polyphonic harmony.

## Example conversations

```text
Show me the tracks and clips in this set.
Preview how you would organize everything, but do not change it yet.
Clean the converted melody MIDI on track 4 conservatively.
Create an 8-bar melody that fits tracks 2 and 3, using seed 17.
Make a 4-bar chord progression that works with the selected part of the vocal.
Copy the new clip into Arrangement View at beat 32.
```

!!! note "Designed around Ableton's actual API"
    Track reordering and grouping existing tracks are not automated because the documented Live Object Model does not expose those operations.

## Requirements

- Ableton Live 11 or 12
- Python 3.10 or newer
- An MCP client that can launch a local stdio server
- The optional `audio` dependencies for selected-audio chord generation
- Ableton Live 12.0.5 or newer only when using `create_audio_clip`

The project is MIT licensed and sends no analytics or usage telemetry.
