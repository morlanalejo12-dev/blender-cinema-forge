# Installation

Official installers only: `uv` with its installer, Blender from winget / Homebrew / apt / snap or
`download.blender.org`, ffmpeg from the system package manager.

## 1. Tools

```bash
uv --version
blender --version      # 4.2+; tested 4.2.22, 4.5.3 and 5.2.2
ffmpeg -version
```

## 2. MCP backend (pick one, optional for plates)

Both listen on port 9876: keep **one** add-on active. Details and the capability table in
[`references/mcp-backends.md`](.claude/skills/blender-cinema/references/mcp-backends.md).

### ahujasid (default)

```bash
uvx mcp-for-blender install-addon
claude mcp add blender uvx mcp-for-blender
export BLENDER_MCP_SAFE_MODE=1
```

In Blender: `Edit > Preferences > Add-ons` → **Interface: MCP for Blender**. The server starts by itself.
The repo's `.mcp.json` already points to this backend.

### Official Blender Lab (alternative)

**Requires Blender 5.1 or newer.** It runs model code without guards: blender.org recommends running it
in a virtual machine or without access to sensitive data.

1. Install the extension from <https://www.blender.org/lab/mcp-server/#addon> (drag it into Blender
   twice: the first time adds the Blender Lab repository, the second installs the add-on).
2. Install the server: the `.mcpb` bundle from <https://projects.blender.org/lab/blender_mcp/releases>
   if your client supports it, or from source following the repo's `Setup` wiki page.
3. Register it in Claude Code with the command the wiki gives for your install.
4. `export BLENDER_MCP_BACKEND=official`

## 3. Skill and verification

```bash
cp -r .claude/skills/blender-cinema ~/.claude/skills/
python3 .claude/skills/blender-cinema/scripts/doctor.py --strict     # includes the mcp_backend line
bash .claude/skills/blender-cinema/scripts/selfcheck.sh
```

If Blender cannot open its interface on that machine, the add-on stays installed and the server can be
started by hand from the `N` panel → **MCP for Blender** the next time Blender opens.
