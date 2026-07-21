# Privacy and architecture

Everything runs locally. The MCP client launches the Python server over stdio; the server talks to the Ableton Remote Script over a TCP socket, normally on `localhost:9877`.

```text
MCP client  ⇄  Python MCP server  ⇄  TCP socket  ⇄  Ableton Remote Script  ⇄  Live Object Model
```

## Data handling

- No analytics or usage telemetry is transmitted.
- The bundled telemetry hooks are local no-ops.
- Track, clip, device, and note data is requested from the open Live set only when a tool needs it.
- `generate_chords_for_selected_audio` reads only the source-file range mapped
  to the selected Arrangement Loop or Detail View clip. `librosa` and
  `soundfile` decode and analyze that range in the local MCP server process;
  audio samples are not sent across the MCP protocol to the assistant or to a
  hosted analysis service. The server derives beat-aligned pitch-class evidence
  directly from audio; it does not create an intermediate MIDI transcription.
- Generated MIDI and organization plans are computed locally.
- No cloud service is required by the server itself.

Your MCP client may have its own data-handling policy. Review that separately if session names, device names, or MIDI content are sensitive.

## Safety model

- `preview_session_sort` and `preview_converted_midi_cleanup` are read-only previews.
- `sort_session` and `clean_converted_midi` group their changes into one Ableton Undo step.
- Organization is idempotent: rerunning it does not repeatedly prepend category codes.
- Generation refuses to overwrite an occupied Session slot.
- Selected-audio generation refuses to overlap an existing Arrangement clip on
  an existing target track, or to use a Session target without an empty slot.
  It validates the request before mutation, groups creation into one Ableton
  Undo step when Live provides undo grouping, and attempts to remove a partial
  generated clip or newly created track if creation fails. A user-owned target
  track is never deleted during rollback.
- `create_audio_clip` requires an absolute path and imports the file through
  Live's API; selected-audio analysis instead uses the source path reported by
  the selected Live clip.

## Limits

Selected-audio chord generation can infer pitch from a warped, monophonic
Arrangement audio clip. It requires the optional `audio` dependencies, a source
file visible to the MCP server, at least two warp markers, and a Warp mode other
than Re-Pitch. One request can analyze at most 300 seconds of mapped source
audio. It is not a polyphonic transcription or chord-recognition tool. Its
output is a newly generated MIDI chord clip.
The other harmony tools still use MIDI note data only, and audio-to-MIDI cleanup
still operates on MIDI clips that Live has already converted.

Although `ABLETON_HOST` can point the MCP server at another machine, selected-
audio analysis works only when the source path reported by Live is also readable
from the MCP server's filesystem. The normal same-computer setup satisfies this
condition.

Track reordering and grouping existing tracks are not exposed by Ableton's documented Live Object Model and are intentionally not simulated.
