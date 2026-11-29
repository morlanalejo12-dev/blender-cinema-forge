# Security

## Attack surface

The MCP add-on opens a TCP socket on `localhost:9876` **without authentication or encryption**: anyone
who reaches the port can run arbitrary Python inside Blender. `execute_blender_code` is remote code
execution by design.

## Rules

- Keep `BLENDER_HOST=localhost`. Do not expose the port to the LAN.
- For remote access, use an SSH tunnel:
  `ssh -L 9876:localhost:9876 user@host`
- `BLENDER_MCP_SAFE_MODE=1` validates scripts before they run (ahujasid backend; it covers the MCP path only).
- Save the `.blend` before every `execute_blender_code`.
- One MCP server instance at a time.

## Binaries

Everything installs from official sources: the `uv` installer, Homebrew, winget, apt/snap or tarballs
from `download.blender.org`. No third-party mirrors. Assets are checked by sha256 in `CREDITS.md`.
