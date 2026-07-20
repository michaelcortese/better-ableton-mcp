# Privacy and architecture

Everything runs locally. The MCP client launches the Python server over stdio; the server talks to the Ableton Remote Script over a TCP socket, normally on `localhost:9877`.

```text
MCP client  ⇄  Python MCP server  ⇄  TCP socket  ⇄  Ableton Remote Script  ⇄  Live Object Model
```

## Data handling

- No analytics or usage telemetry is transmitted.
- The bundled telemetry hooks are local no-ops.
- Track, clip, device, and note data is requested from the open Live set only when a tool needs it.
- Generated MIDI and organization plans are computed locally.
- No cloud service is required by the server itself.

Your MCP client may have its own data-handling policy. Review that separately if session names, device names, or MIDI content are sensitive.

## Safety model

- `preview_session_sort` and `preview_converted_midi_cleanup` are read-only previews.
- `sort_session` and `clean_converted_midi` group their changes into one Ableton Undo step.
- Organization is idempotent: rerunning it does not repeatedly prepend category codes.
- Generation refuses to overwrite an occupied Session slot.
- Audio files must be addressed by an absolute path and are imported through Live's API.

## Limits

The integration does not infer pitch from audio. Harmony analysis and generation use MIDI note data only. Audio-to-MIDI cleanup operates on MIDI clips that Live has already converted.

Track reordering and grouping existing tracks are not exposed by Ableton's documented Live Object Model and are intentionally not simulated.
