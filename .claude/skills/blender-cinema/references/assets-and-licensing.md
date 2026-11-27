# Assets

## Fuentes limpias (sin registro, sin key)

| Fuente | Qué | Licencia |
| --- | --- | --- |
| polyhaven.com | HDRI, PBR, modelos escaneados | CC0 |
| ambientcg.com | Materiales, HDRI | CC0 |
| poly.pizza | Modelos low-poly | CC0 / CC-BY |
| kenney.nl | Props, UI, audio | CC0 |
| Wikimedia Commons | Referencia, texturas | dominio público / CC-BY |
| NASA / ESA | Cielos, terreno planetario | dominio público |
| freesound.org | Foley (filtrar CC0) | CC0 / CC-BY |
| pixabay.com | Música y ambience | licencia Pixabay |

## Con atribución obligatoria

Sketchfab (CC-BY), Mixamo (gratis con cuenta Adobe), Incompetech (CC-BY). La línea va a `CREDITS.md`
en el momento de importar, no al final.

## Prohibido

Mirrors tipo Softpedia o CNET para binarios. Instaladores `.exe` de sitios de descarga. Modelos sin
licencia declarada. Packs de 512 px para planos 4K.

## Flujo

```bash
python3 scripts/fetch_asset.py --source polyhaven --type hdris --query sunset --search-only
python3 scripts/fetch_asset.py --source polyhaven --type hdris --query sunset --id kloofendal_48d_partly_cloudy --resolution 2k
```

Verificá el sha256 en `CREDITS.md` y abrí el asset en Blender antes de usarlo.

## Regla de oro

Sin licencia escrita, no entra.
