Install and verify the Blender Cinema Forge stack. Work until `doctor.py --strict` passes.

1. Detect the OS. macOS uses Homebrew, Windows winget, Linux the native package manager.
2. `uv` with the official installer. Not `pip install uv`.
3. Blender 4.5 LTS if missing. Check `blender --version`.
4. ffmpeg and ffprobe. Check `ffmpeg -version`.
5. `uvx mcp-for-blender install-addon`, enable "Interface: MCP for Blender" in Preferences,
   start the server with `N` > Start MCP Server, check port 9876.
6. `claude mcp add blender uvx mcp-for-blender`. Alternative with Blender 5.1+: the official Blender
   Lab MCP, see `INSTALL.md` (one add-on active at a time: both use port 9876).
7. Export `BLENDER_MCP_SAFE_MODE=1` in the shell profile.
8. `python3 .claude/skills/blender-cinema/scripts/doctor.py --strict`.
9. `bash .claude/skills/blender-cinema/scripts/selfcheck.sh`.

Official installers only: Homebrew, winget, apt or PyPI. If a step fails, use the official alternative
from the same vendor.
