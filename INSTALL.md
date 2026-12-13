# Installation

Official installers only: `uv` with its installer, Blender from winget / Homebrew / apt / snap or
`download.blender.org`, ffmpeg from the system package manager.

## 1. Tools

One command checks everything, prints the official install command for each missing tool, and
offers to install it (it asks before each one):

```bash
python3 .claude/skills/blender-cinema/scripts/doctor.py --install   # Windows: py or python
```

| Tool | Needed for | Windows | macOS | Linux |
| --- | --- | --- | --- | --- |
| Python 3.10+ | every script | `winget install -e --id Python.Python.3.12` | `brew install python@3.12` | `sudo apt-get install -y python3` |
| Blender 4.2+ | scenes, plates, guide clips | `winget install -e --id BlenderFoundation.Blender` | `brew install --cask blender` | `sudo snap install blender --classic` |
| ffmpeg + ffprobe | lint, masks, clips, previews | `winget install -e --id Gyan.FFmpeg` | `brew install ffmpeg` | `sudo apt-get install -y ffmpeg` |
| uv (optional) | the live MCP backend only | astral.sh installer (`doctor.py` prints it) | same | same |
| GPU (optional) | fast Cycles (OptiX, CUDA, HIP, Metal, oneAPI on Arc) | driver from the GPU vendor | built in | driver from the GPU vendor |

No GPU Cycles can use (integrated Intel UHD, for example)? Cycles renders on the CPU, minutes per
plate. `forge.py --engine eevee` renders a plate in seconds on any GPU, integrated included.

Measured on 2026-11-30 (i7-12650H, Intel UHD, Blender 5.2.2; one 1080×1920 night-street plate,
alternating runs): Cycles 64 samples 157–178 s, Eevee 16 samples 7 s. Capping bounces and raising the
adaptive threshold made no measurable difference: Blender's defaults already use adaptive sampling
and the denoiser. On a machine without a GPU for Cycles, Eevee is the speed-up.

Check by hand:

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
uvx mcp-for-blender==2.3.4 install-addon
claude mcp add blender uvx mcp-for-blender==2.3.4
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

Open Claude Code in the checkout to use the skill and its [visual reference catalog](examples/README.md).
For global discovery, keep the checkout on disk and link its skill directory from your personal skills folder.
From the repository root on Windows (PowerShell):

```powershell
$skillsDir = Join-Path $HOME ".claude/skills"
New-Item -ItemType Directory -Force -Path $skillsDir | Out-Null
New-Item -ItemType Junction -Path (Join-Path $skillsDir "blender-cinema") -Target (Resolve-Path .claude/skills/blender-cinema).Path
```

On macOS or Linux:

```bash
mkdir -p ~/.claude/skills
ln -s "$(pwd)/.claude/skills/blender-cinema" ~/.claude/skills/blender-cinema
```

Use an empty destination name. If an older copy occupies it, move that copy to a backup first.
The link keeps the installed skill and the checkout's scenes on the same revision. Verify from the repository root:

```bash
python3 .claude/skills/blender-cinema/scripts/doctor.py --strict     # includes the mcp_backend line
bash .claude/skills/blender-cinema/scripts/selfcheck.sh
```

If Blender cannot open its interface on that machine, the add-on stays installed and the server can be
started by hand from the `N` panel → **MCP for Blender** the next time Blender opens.
