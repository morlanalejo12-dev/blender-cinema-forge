# Seguridad

## Superficie de riesgo

El addon MCP abre un socket TCP en `localhost:9876` **sin autenticación ni cifrado**: cualquiera
que alcance el puerto puede ejecutar Python arbitrario dentro de Blender. `execute_blender_code`
es ejecución remota de código por diseño.

## Reglas

- Dejá `BLENDER_HOST=localhost`. No expongas el puerto a la LAN.
- Si necesitás acceso remoto, túnel SSH:
  `ssh -L 9876:localhost:9876 usuario@host`
- `BLENDER_MCP_SAFE_MODE=1` valida scripts antes de correrlos.
- Guardá el `.blend` antes de cada `execute_blender_code`.
- Una sola instancia del servidor MCP a la vez.

## Binarios

Todo se instala desde fuentes oficiales: instalador de `uv`, Homebrew, winget, apt/snap o tarballs
de `download.blender.org`. Sin mirrors de terceros. Los assets se verifican por sha256 en `CREDITS.md`.
