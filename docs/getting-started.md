# Getting started

This guide walks you through installing Better Ableton MCP and making your first request. You'll need Ableton Live 11 or 12, Python 3.10+, and an MCP client.

## Quick install (2 steps)

### 1. Install the Remote Script

Copy the `BetterAbletonMCP_Remote_Script` folder from this repo into your Ableton User Library:

| Platform | Path |
|---|---|
| **Windows** | `%USERPROFILE%\Documents\Ableton\User Library\Remote Scripts\` |
| **macOS** | `~/Music/Ableton/User Library/Remote Scripts/` |

Then restart Ableton Live. Go to **Preferences → Link, Tempo & MIDI** and select **BetterAbletonMCP_Remote_Script** as a Control Surface. Leave Input and Output as `None`.

### 2. Install the Python server

Open a terminal in the repository folder:

=== "Windows (PowerShell)"

    ```powershell
    py -m venv .venv
    .\.venv\Scripts\Activate.ps1
    pip install -e .
    ```

=== "macOS / Linux"

    ```bash
    python3 -m venv .venv
    source .venv/bin/activate
    pip install -e .
    ```

---

## Optional extras

### Generate chords from selected audio

If you want to create chord progressions from a vocal or instrumental audio clip:

```bash
pip install -e ".[audio]"
```

This installs `librosa` and `soundfile` for local pitch detection. Audio never leaves your machine.

### Hosted chord theory (THIRI)

For enriched chord analysis, reharmonization, or advanced voicings, get a key from [THIRI Innovate](https://build.thiri.ai/innovate/). Then expose it to the MCP server:

| Variable | Default | Purpose |
|---|---|---|
| `THIRI_API_KEY` | *(unset)* | Bearer credential for THIRI |
| `THIRI_API_URL` | `https://chords.thiri.ai` | API endpoint |
| `THIRI_TIMEOUT_SECONDS` | `8` | Request timeout |

Example MCP client config with THIRI:

```json
{
  "mcpServers": {
    "better-ableton": {
      "command": "/absolute/path/.venv/bin/python",
      "args": ["-m", "better_ableton_mcp.server"],
      "cwd": "/absolute/path/better-ableton-mcp",
      "env": {
        "THIRI_API_KEY": "your_rotated_key_here"
      }
    }
  }
}
```

!!! warning "Never commit your key"
    Rotate any key that's been pasted into chat, logs, or commits.

---

## Add to your MCP client

=== "Claude Desktop"

    Open **Settings → Developer → Edit Config** and add:

    ```json
    {
      "mcpServers": {
        "better-ableton": {
          "command": "C:\\absolute\\path\\to\\.venv\\Scripts\\python.exe",
          "args": ["-m", "better_ableton_mcp.server"],
          "cwd": "C:\\absolute\\path\\to\\better-ableton-mcp"
        }
      }
    }
    ```

=== "Hermes / Continue / Other"

    ```json
    {
      "mcpServers": {
        "better-ableton": {
          "command": "/absolute/path/.venv/bin/python",
          "args": ["-m", "better_ableton_mcp.server"],
          "cwd": "/absolute/path/better-ableton-mcp"
        }
      }
    }
    ```

!!! tip "Use absolute paths"
    Relative paths won't work. Replace the placeholders with your actual filesystem paths.

---

## Make your first request

1. **Open any Live set** with the Remote Script enabled
2. **Restart** your MCP client
3. **Ask:**

```text
Inspect this Ableton set. Show me the tempo, tracks, and what's on each track.
```

You should see a response listing your tracks, clips, and devices. If it says "Could not connect," confirm Live is running and the Control Surface is selected, then restart your client.

---

## Verify optional features

### Audio analysis

To test vocal chord generation, click a warped monophonic audio clip in Arrangement View and ask:

```text
Make a chord progression that goes with the selected vocal clip.
```

### THIRI integration

With `THIRI_API_KEY` set, ask for enriched analysis:

```text
Analyze the MIDI progression on track 2 with theory_provider="thiri".
```

---

## Troubleshooting

| Problem | Fix |
|---|---|
| **Could not connect** | Confirm Live is running + Control Surface selected. Restart MCP client. |
| **Browser unavailable** | Wait for Live to finish loading its Browser and retry. |
| **Audio analysis fails** | Install `.[audio]` extras. Confirm the clip is warped, monophonic, and using a mode other than Re-Pitch. |
| **THIRI key not working** | Verify the env var is set in the MCP client config, not in `.env`. Rotate the key if exposed. |
| **Wrong track changed** | Track indices are zero-based. Call `get_session_info` first. |
| **Arrangement MIDI not detected** | Update the Remote Script folder from the latest repo version and restart Live. |
| **Audio file unreadable** | Live and the MCP server must see the same file path. Convert to WAV if a compressed format fails. |

### Connection settings

| Variable | Default | Purpose |
|---|---|---|
| `ABLETON_HOST` | `localhost` | Machine running Ableton |
| `ABLETON_PORT` | `9877` | Remote Script TCP port |

---

## Next steps

- [Browse example conversations](examples.md) — copy-paste recipes
- [See all 32 tools](tool-index.md) — every capability at a glance
- [Music creation guide](features/music-creation.md) — harmony, generation, cleanup
- [Live control guide](features/live-control.md) — session, browser, arrangement
- [Organization guide](features/organization.md) — tidy your sets