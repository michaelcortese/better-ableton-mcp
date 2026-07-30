# Better Ableton MCP

> Chat with your Ableton Live set. Ask in plain English — your AI assistant controls Live directly.

[Install in 2 minutes](getting-started.md){ .md-button .md-button--primary }
[Browse example conversations](examples.md){ .md-button }
[See all 32 tools](tool-index.md){ .md-button }

---

## What do you want to do?

<div class="grid cards" markdown>

-   :material-magnify: **Inspect a set**

    ---

    See every track, clip, and device in your current project. Good first call in any session.

    [:octicons-arrow-right-24: Get started](getting-started.md#4-verify-the-connection)

-   :material-palette-swatch: **Organize and clean up**

    ---

    Rename and recolor tracks by category. Normalize clip names. One undoable pass.

    [:octicons-arrow-right-24: Organization guide](features/organization.md)

-   :material-music-note: **Write parts that fit**

    ---

    Create melodies or chords matched to existing MIDI. Generate progressions from vocals.

    [:octicons-arrow-right-24: Music creation guide](features/music-creation.md)

-   :material-broom: **Clean messy MIDI**

    ---

    Remove artifacts from Ableton's audio-to-MIDI conversion. Preview before applying.

    [:octicons-arrow-right-24: Cleanup guide](features/music-creation.md#clean-ableton-audio-to-midi-conversions)

-   :material-controller: **Control Live**

    ---

    Browse and load devices, control transport, build arrangements from Session clips.

    [:octicons-arrow-right-24: Live control guide](features/live-control.md)

-   :material-shield-check: **Understand privacy**

    ---

    Everything runs locally. No analytics, no telemetry. Optional hosted features opt-in only.

    [:octicons-arrow-right-24: Privacy & architecture](privacy.md)

</div>

---

## Popular recipes

```text
"Inspect this set and tell me what's in it."
"Sort the session: rename tracks, recolor, normalize clips."
"Create an 8-bar melody for tracks 2 and 3, seed 17."
"Make chords that go with the selected vocal clip."
"Clean the converted melody on track 7 at strength 0.5."
"Analyze harmony on tracks 2-6 and tell me the key."
"Reharmonize C, Am, F, G using secondary dominants."
"Load a 909 kit onto track 0."
"Copy session slot 1 from track 5 to arrangement beat 32."
```

[:fontawesome-solid-book: Full example conversations →](examples.md)

## Setup at a glance

1. Copy `BetterAbletonMCP_Remote_Script/` into Ableton's Remote Scripts folder
2. Restart Live, select it as a Control Surface
3. `pip install -e .` from this repo
4. Add the server to your MCP client with absolute paths
5. Ask *"Inspect this Ableton set"*

```json
{
  "mcpServers": {
    "better-ableton": {
      "command": "/absolute/path/to/.venv/bin/python",
      "args": ["-m", "better_ableton_mcp.server"],
      "cwd": "/absolute/path/to/better-ableton-mcp"
    }
  }
}
```

[:fontawesome-solid-rocket: Full installation guide →](getting-started.md)

## Requirements

- Ableton Live 11 or 12
- Python 3.10+
- Any MCP client
- Optional: `pip install -e ".[audio]"` for vocal chord generation
- Optional: [THIRI API key](https://build.thiri.ai/innovate/) for hosted chord theory