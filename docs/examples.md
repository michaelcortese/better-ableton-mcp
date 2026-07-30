# Example conversations

Copy and adapt these recipes to get useful results fast. Replace track numbers, seeds, and other values with your own.

!!! tip "Start every session with an inspection"
    **Always inspect the set first.** Track indices are zero-based and change between sessions. A quick inspection lets the assistant resolve "the bass track" or "slot 3" safely.

---

## :material-magnify: Orient yourself

```text
Inspect this Ableton set. Summarize the tempo, time signature, transport state,
tracks, track types, devices, and occupied Session slots. End with the zero-based
track indices I should use in later requests.
```

## :material-palette-swatch: Tidy a set

=== "Preview first (recommended)"

    ```text
    Preview a complete organization pass. Show every proposed track and clip
    rename, category, and color, but do not change Live yet.

    The preview looks good. Apply that exact organization pass.
    ```

=== "Light touch"

    ```text
    Recolor the set by category and normalize generic clip names, but keep all
    existing track names. Preview first; apply if unambiguous.
    ```

=== "One-liner"

    ```text
    Sort this set: rename tracks, recolor, normalize clips.
    ```

## :material-music-note: Write a melody that fits

```text
Inspect the set. Find the tracks named Bass, Keys, and Guitar. Analyze their
MIDI and explain the key before creating anything.

Create an 8-bar melody from those tracks at density 0.45 with seed 17. Put it
on a new MIDI track in the first empty Session slot.
```

For a Group Track, its descendant MIDI tracks are included automatically.

## :material-piano: Write chords under existing material

```text
Analyze the MIDI on Lead and Countermelody (Arrangement only). Create a 16-bar
chord clip at density 0.35, seed 9. Put it in the first empty slot on the
"Harmony Bed" MIDI track.
```

## :material-microphone: Generate chords from a vocal

```text
Make a chord progression that goes with the selected vocal clip. Use seed 12.
```

The defaults analyze the entire clip, create a new MIDI track, and trim the last
chord to the clip's exact end. For a specific phrase, select it and press
**Cmd-L** (macOS) / **Ctrl-L** (Windows) to enable the Arrangement Loop, then:

```text
Generate chords for the looped phrase. Use selection_mode="loop".
```

## :material-music-accidental-double-flat: Find the key and chords

```text
Analyze the harmony in tracks 2 through 6. What key are we in?

Detect the chord progression on track 2, one chord per bar.
```

## :material-swap-horizontal: Reharmonize a progression

Requires `THIRI_API_KEY`. Only chord symbols and key are sent; no MIDI or audio.

```text
Analyze the MIDI progression on tracks 2 and 5. Then reharmonize the detected
chords using secondary dominants in the inferred key.
```

## :material-broom: Clean noisy audio-to-MIDI

=== "Melody conversion"

    ```text
    Preview cleanup on track 6 in melody mode at strength 0.45.
    If fewer than 15% of notes would be removed, apply it.
    ```

=== "Harmony conversion"

    ```text
    Preview cleanup on track 3 in harmony mode at strength 0.55.
    Show per-clip counts and first removal examples. Wait for approval.
    ```

## :material-drama-masks: Audition repeatable variants

```text
Analyze tracks 1 and 4 once. Create three 4-bar melody variants using density 0.6
and seeds 11, 12, and 13. Put each in a different empty slot on track 8. Name
each clip with its seed.
```

Seeds make ideas reproducible. Change one number for a different variant.

## :material-music-box: Load an instrument

```text
Inspect the set. Create a MIDI track named "Lead". Browse the Sounds category for
analog lead presets. Show me five choices with URIs; don't load yet.

Load the second choice onto the Lead track. Confirm the device appeared.
```

## :material-drum: Load a drum kit

```text
Create a MIDI track at the end, name it "Kit". Browse drums for a 909-style kit.
Load a Drum Rack and that kit. Confirm the devices.
```

## :material-page-layout-body: Build an arrangement

```text
Inspect track 5. Copy session slot 1 to arrangement beats 0, 16, 32, and 48.
Switch to Arrangement View and summarize the timeline.
```

In 4/4: beat 16 = bar 5, beat 32 = bar 9.

## :material-music-note-eighth: Program exact MIDI notes

```text
Create a 4-beat MIDI clip in session slot 0 on track 2. Add: C3 (48) at beat 0
for 1 beat, Eb3 (51) at beat 1 for 1 beat, G3 (55) at beat 2 for 1 beat, and
Bb3 (58) at beat 3 for 1 beat. Velocity 96. Name it "Cm7 Arpeggio".
```

## :material-file-import: Import an audio file

Requires Ableton Live 12.0.5+.

```text
Inspect the set and find audio track "Reference". Import C:\Audio\mix-ref.wav
into session slot 2. Name it "Mix Reference". Don't start playback.
```

## :material-magic-staff: The reusable formula

Strong requests include five pieces:

```text
Inspect [scope] first. Then [action] using [constraints]. Put the result at
[destination]. Do not [overwrite/play/apply] without [approval]. Report [result].
```

---

## Know the limits

The server **cannot**: reorder tracks, group existing tracks, do polyphonic audio transcription, or overwrite occupied targets during generation. Selected-audio chords require warped, monophonic Arrangement clips (no Re-Pitch). When in doubt, inspect and preview first.