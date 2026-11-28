Instalá y verificá el stack de Blender Cinema Forge. Trabajá hasta que `doctor.py --strict` pase.

1. Detectá SO. macOS usa Homebrew, Windows winget, Linux el gestor nativo.
2. `uv` con el instalador oficial. No `pip install uv`.
3. Blender 4.5 LTS si falta. Verificá `blender --version`.
4. ffmpeg y ffprobe. Verificá `ffmpeg -version`.
5. `uvx mcp-for-blender install-addon`, habilitá "Interface: MCP for Blender" en Preferences,
   arrancá el servidor con `N` > Start MCP Server, comprobá el puerto 9876.
6. `claude mcp add blender uvx mcp-for-blender`. Alternativa con Blender 5.1+: el MCP oficial de
   Blender Lab, ver `INSTALL.md` (un solo addon activo: ambos usan el puerto 9876).
7. Exportá `BLENDER_MCP_SAFE_MODE=1` en el perfil de shell.
8. `python3 .claude/skills/blender-cinema/scripts/doctor.py --strict`.
9. `bash .claude/skills/blender-cinema/scripts/selfcheck.sh`.

Solo instaladores oficiales, Homebrew, winget, apt o PyPI. Si un paso falla, usá la alternativa
oficial del mismo fabricante.
