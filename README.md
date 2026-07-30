# Better Ableton MCP

> **Chat with Ableton Live.** Ask your AI assistant to tidy your set, write parts that fit the music, or clean up messy MIDI conversions — all through natural language.

[Documentation](https://michaelcortese.github.io/better-ableton-mcp/) · [Quickstarts](https://michaelcortese.github.io/better-ableton-mcp/examples/) · [Tool reference](https://michaelcortese.github.io/better-ableton-mcp/tool-index/)

---

## ⚡ Quickstart

**What can you say to it?**

| I want to… | Just ask |
|---|---|
| See what's in my set | *"Inspect this Ableton set."* |
| Clean up messy tracks | *"Sort this set: rename and recolor everything."* |
| Write a melody that fits | *"Create an 8-bar melody for tracks 2 and 3, seed 17."* |
| Write chords under a vocal | *"Make chords that go with the selected vocal clip."* |
| Fix noisy MIDI conversions | *"Clean the converted melody on track 7 at strength 0.5."* |
| Find the key of a section | *"Analyze the harmony in tracks 2 through 6."* |
| Reharmonize a progression | *"Reharmonize C, Am, F, G using modal interchange."* |
| Load an instrument | *"Browse drums and load a 909 kit onto track 0."* |
| Build an arrangement | *"Copy session clip 1 from track 5 to arrangement beat 32."* |

## 🔧 Install (2 minutes)

```bash
# 1. Copy the Remote Script into Ableton
#    BetterAbletonMCP_Remote_Script/  →  your User Library/Remote Scripts/

# 2. Restart Live, select it as a Control Surface (Input/Output: None)

# 3. Install the server
python -m venv .venv && source .venv/bin/activate
pip install -e .

# 4. Add to your MCP client
```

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

**Optional:** `pip install -e ".[audio]"` to generate chords from vocal clips.  
**Optional:** Set `THIRI_API_KEY` for hosted chord theory and voicings.

## 🎯 What it does

Better Ableton MCP is a local MCP server + Ableton Remote Script that lets your AI assistant control Live directly. It combines:

- **Live control** — inspect tracks, create clips, load devices, control transport, build arrangements
- **Organization** — deterministic track/clip naming and coloring, safe to run repeatedly
- **Music creation** — write melodies and chords that fit existing material; generate chord progressions from vocal audio
- **MIDI cleanup** — remove artifacts from Ableton's audio-to-MIDI conversion

No analytics. No telemetry. All music analysis happens locally unless you opt into optional THIRI hosted features.

## 📖 Where to go next

- [**Getting Started**](https://michaelcortese.github.io/better-ableton-mcp/getting-started/) — full install + troubleshooting
- [**Example Conversations**](https://michaelcortese.github.io/better-ableton-mcp/examples/) — copy-paste recipes for common tasks
- [**Tool Index**](https://michaelcortese.github.io/better-ableton-mcp/tool-index/) — every tool at a glance
- [**API Reference**](https://michaelcortese.github.io/better-ableton-mcp/api-reference/) — detailed parameters and responses

## 🛠 Requirements

- Ableton Live 11 or 12
- Python 3.10+
- An MCP client (Claude Desktop, Hermes, Continue, etc.)

## 📄 License

MIT. See `LICENSE` and `NOTICE.md`.