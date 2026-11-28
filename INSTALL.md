# Instalación

Instaladores oficiales solamente: `uv` con su instalador, Blender desde winget / Homebrew / apt / snap o
`download.blender.org`, ffmpeg con el gestor del sistema.

## 1. Herramientas

```bash
uv --version
blender --version      # 4.2+; probado 4.2.22, 4.5.3 y 5.2.2
ffmpeg -version
```

## 2. Backend MCP (elegí uno)

Los dos escuchan en el puerto 9876: dejá **un solo** addon activo. Detalle y tabla de capacidades en
[`references/mcp-backends.md`](.claude/skills/blender-cinema/references/mcp-backends.md).

### ahujasid (por defecto)

```bash
uvx mcp-for-blender install-addon
claude mcp add blender uvx mcp-for-blender
export BLENDER_MCP_SAFE_MODE=1
```

En Blender: `Edit > Preferences > Add-ons` → **Interface: MCP for Blender**. El servidor arranca solo.
`.mcp.json` del repo ya apunta a este backend.

### Oficial de Blender Lab (alternativa)

**Requiere Blender 5.1 o más nuevo.** Ejecuta el código del modelo sin guardas: blender.org recomienda
correrlo en una máquina virtual o sin acceso a datos sensibles.

1. Instalá la extensión desde <https://www.blender.org/lab/mcp-server/#addon> (arrastrar a Blender dos
   veces: la primera agrega el repositorio de Blender Lab, la segunda instala el addon).
2. Instalá el servidor: el bundle `.mcpb` de <https://projects.blender.org/lab/blender_mcp/releases> si tu
   cliente lo soporta, o desde el código siguiendo la wiki `Setup` del repo.
3. Registralo en Claude Code con el comando que indique la wiki para tu instalación.
4. `export BLENDER_MCP_BACKEND=official`

## 3. Skill y verificación

```bash
cp -r .claude/skills/blender-cinema ~/.claude/skills/
python3 .claude/skills/blender-cinema/scripts/doctor.py --strict     # incluye la línea mcp_backend
bash .claude/skills/blender-cinema/scripts/selfcheck.sh
```

Si Blender no puede abrir la interfaz en esa máquina, el addon queda instalado y el servidor se
arranca a mano desde el panel `N` → **MCP for Blender** la próxima vez que abras Blender.
