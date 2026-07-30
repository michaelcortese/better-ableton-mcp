# Contributing

Thank you for considering a contribution to Better Ableton MCP. This document
describes how to set up, test, and propose changes.

## Development environment

**Requirements:** Python 3.10+, Ableton Live 11 or 12 (for Live-integration
testing only), and git.

```powershell
# Clone and set up a virtual environment
git clone https://github.com/michaelcortese/better-ableton-mcp.git
cd better-ableton-mcp
py -m venv .venv
.\.venv\Scripts\Activate.ps1

# Install in editable mode with dev and audio dependencies
pip install -e ".[dev,audio]"
```

The harmony and organization engines are pure Python and do not require
Ableton Live. Most tests can run without the Remote Script.

## Running tests

```powershell
pytest
```

Integration tests that require a running Ableton instance with the Remote
Script enabled are skipped automatically when the connection is unavailable.

## Code style

This project uses [ruff](https://docs.astral.sh/ruff/) for linting and
formatting:

```powershell
ruff check src tests
ruff format src tests
```

Run `ruff` before committing. CI enforces a clean lint pass.

## Pull request workflow

1. **Fork** the repository on GitHub.
2. **Create a branch** from `main` with a descriptive name:
   ```powershell
   git checkout -b feat/my-feature
   ```
3. **Make changes** with clear, focused commits. Prefer small, reviewable
   diffs over large monolithic PRs.
4. **Add tests** for new behavior. Existing tests must continue to pass.
5. **Run lint and tests** locally:
   ```powershell
   ruff check src tests && pytest
   ```
6. **Push** and open a pull request against `main`.

### PR checklist

- [ ] Branch is based on an up-to-date `main`.
- [ ] All new MCP tools include a docstring with parameter descriptions.
- [ ] All new MCP tools are listed in `docs/tool-index.md`.
- [ ] Pure-Python changes are covered by tests that run without Ableton.
- [ ] `ruff check src tests` passes with no errors.
- [ ] Commit messages describe *what* changed and *why*.

## Testing with Ableton

Some features require a running Ableton Live instance:

1. Copy `BetterAbletonMCP_Remote_Script/` into your User Library's Remote
   Scripts folder.
2. In Live, select **BetterAbletonMCP_Remote_Script** under
   Preferences → Link, Tempo & MIDI → Control Surface.
3. Verify the Remote Script is listening on TCP port 9877.
4. Run the MCP server and test tools that hit Live's data model.

Live integration tests that need the remote connection are decorated with
`@pytest.mark.live` and skip automatically when the connection is absent.

## Documentation

When adding or changing an MCP capability (tool, parameter, resource, or
behavior), update the corresponding documentation:

- `docs/tool-index.md` — add the tool to the appropriate category table.
- `docs/api-reference.md` — document the new tool with parameters, types,
  defaults, and an example prompt.
- `docs/features/` — update the feature guide if the change affects a
  described workflow.
- `README.md` — update the feature list and examples if the capability
  is user-facing.

## THIRI integration

Optional hosted theory and voicing features use the [THIRI REST
API](https://chords.thiri.ai). To test these locally, set a
`THIRI_API_KEY` environment variable with a valid key from
[THIRI Innovate](https://build.thiri.ai/innovate/). Never commit the key.

## License

By contributing you agree that your work will be licensed under the MIT
license (see `LICENSE`).