# Getting started

The integration has two local pieces: an Ableton Remote Script listening inside Live and a Python MCP server used by your assistant.

## 1. Install the Remote Script

Copy the repository's `AbletonOrganizer_Remote_Script` folder into your Ableton User Library's `Remote Scripts` folder. On Windows this is commonly:

```text
%USERPROFILE%\Documents\Ableton\User Library\Remote Scripts\
```

Restart Live. In **Preferences → Link, Tempo & MIDI**, select **AbletonOrganizer_Remote_Script** as a Control Surface. Leave its Input and Output set to `None`.

## 2. Install the MCP server

From the repository root:

=== "Windows PowerShell"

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

## 3. Add it to an MCP client

Use absolute paths. A typical configuration is:

```json
{
  "mcpServers": {
    "ableton-organizer": {
      "command": "C:\\absolute\\path\\to\\.venv\\Scripts\\python.exe",
      "args": ["-m", "ableton_organizer_mcp.server"],
      "cwd": "C:\\absolute\\path\\to\\ableton-organizer-mcp"
    }
  }
}
```

On macOS or Linux, point `command` to `.venv/bin/python` and use the appropriate absolute `cwd`.

## 4. Verify the connection

Open a Live set, ensure the Control Surface is enabled, restart the MCP client, and ask:

```text
Get the current Ableton session information.
```

Track and clip indices are zero-based at the protocol level. Ask for session information first whenever the intended track or slot is ambiguous.

## Connection settings

The Remote Script listens on TCP port `9877` by default. The MCP server connects to `localhost`. Override the client side when needed:

| Variable | Default | Purpose |
| --- | --- | --- |
| `ABLETON_HOST` | `localhost` | Host running Ableton Live |
| `ABLETON_PORT` | `9877` | Remote Script socket port |

## Troubleshooting

- **Could not connect:** Confirm Live is running and the Control Surface is selected, then restart the MCP client.
- **Browser unavailable:** Wait for Live to finish loading its Browser and retry.
- **Audio clip import fails:** `create_audio_clip` requires Live 12.0.5+, an audio track, an empty Session slot, and an absolute supported-audio path.
- **Wrong track changed:** Inspect the session first; MCP tool indices start at zero.
