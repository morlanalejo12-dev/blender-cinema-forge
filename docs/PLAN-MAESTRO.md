# Plan maestro: Blender Cinema Forge 2.0

> De "Claude arma una escena" a "Claude dirige un proyecto con criterio de diseño".
> Escrito el 2026-12-03, sobre la base de la v1.6.0, de la comparación con `mromidev/claude-blender-skills`
> y de los comentarios del post (edgymundo, achwan_28, janstegu).

## Estado (actualizado 2026-12-03, v1.8.0)

| Fase | Estado | Qué quedó |
|---|---|---|
| 0 Fundaciones | ✅ hecha | `project.py`, `imgstats.py`, `contact_sheet.py`, tests |
| 1 Director mínimo | ✅ hecha | `director.py`, `reference.py`, `blockout.py`, `lookdev.py` + 8 looks |
| 2 Assets de prueba | ✅ hecha (núcleo) | `asset_swap.py` con encuadre conservado, CREDITS.md, aviso de malla generada |
| 3 El crítico | 🟡 parcial | `critic.py` funciona; falta calibrarlo con 60 imágenes etiquetadas y la prueba a ciegas |
| 4 Movimiento y sonido | ✅ hecha (núcleo) | `motion.py`, `animate.py`, `sound.py`, etapa `animate` del Director, `forge --move baked`, `deliver --film`; faltan trucos de dron (flip, roll), rebote de suspensión y masa con gravedad |
| 5 Biblioteca | 🟡 empezada | 8 looks de 30; arquetipos siguen en 5 |
| 6 Modo película | ⬜ pendiente | |
| 7 Ecosistema | ⬜ pendiente | |

**Dos decisiones que cambiaron respecto del plan original:**

1. **Una sola skill, no una suite de cinco.** Las skills se instalan copiando una carpeta; cinco
   carpetas que se llaman entre sí se rompen en cuanto alguien copia una sola. El modo Director vive
   dentro de `blender-cinema` (sección en `SKILL.md` + `references/director.md`), y se activa solo
   cuando hace falta.
2. **Sin paquete `cinemaforge/` aparte.** Por la misma razón, los módulos compartidos (`project.py`,
   `imgstats.py`, `critic.py`...) son scripts de la skill que se importan entre sí, igual que
   `framing.py` o `clierr.py`. Todo corre con Python puro + ffmpeg fuera de Blender (sin numpy).

---

## 1. El problema a resolver

El comentario más votado lo resume: *"no hay un proceso de diseño real, los resultados son genéricos
[...] ojalá se construyera por etapas: blockout, assets de prueba, y recién ahí construir y probar
distintos looks"*.

Hoy hay dos tipos de skills públicas para Blender:

| Tipo | Ejemplo | Fortaleza | Debilidad |
|---|---|---|---|
| Diario de un video | mromidev | Resultados reales y lecciones concretas | No se reutiliza: los scripts están atados a una escena |
| Pipeline técnico | blender-cinema v1.6 | Reproducible, testeado, un solo comando | Por defecto da escenas simples y "correctas", sin una voz visual |

**La oportunidad:** ser el primer proyecto que junte las dos cosas: un pipeline reproducible **con un
proceso de diseño por etapas**, donde el humano elige entre opciones reales en cada gate y una
herramienta mide si el resultado es genérico.

## 2. Visión y promesa

**Promesa pública:** *"Claude no te da una ciudad genérica. Te muestra 4 looks, vos elegís, y lo
construye contra tu referencia."*

Principios (no negociables, se suman a los 7 de `SKILL.md`):

1. **Referencia antes que geometría.** No hay escena sin al menos una referencia visual o un
   "norte" escrito.
2. **Divergir antes de converger.** Cada etapa creativa produce opciones (3 a 4) y una hoja de
   contactos; el humano elige.
3. **Lo barato primero.** Gris → proxy → asset real → look final. Nunca un render caro para decidir
   algo que se decide en gris.
4. **Assets reales para el héroe.** Los modelos generados (imagen a 3D) sirven como proxy o para
   planos lejanos, nunca como héroe en primer plano.
5. **Si el héroe falla, se cambia el héroe.** La cámara, el recorrido y el set se conservan.
6. **El gusto se mide.** Cada imagen tiene un puntaje de "genericidad" y se compara con la referencia.
7. **Todo queda registrado.** `project.json` guarda cada decisión, cada variante descartada y el porqué.

## 3. Pilares del proyecto

| # | Pilar | Qué es | Estado hoy |
|---|---|---|---|
| A | **Director** | Proceso por etapas con gates y variantes | No existe |
| B | **Motor** | forge, move, still, guide, packs | Existe (v1.6) |
| C | **Biblioteca de looks** | Looks como datos (luz, paleta, lente, atmósfera) | 1 look y 1 luz |
| D | **Assets** | Proxy → real, licencias, normalización de escala | Parcial (`fetch_asset.py`) |
| E | **Crítico** | Métricas de genericidad, comparación con referencia, revisión con visión | Solo el lint técnico |
| F | **Movimiento y sonido** | Trayectorias físicas, rigs de vehículos y drones, sonido desde el movimiento | Movimientos de cámara horneados |
| G | **Modo película** | Continuidad entre planos, exportar el corte, render distribuido | Shotlist básico |
| H | **Comunidad** | Showcase, retos, packs de looks de la comunidad, contenido | Showcase con 4 piezas |

## 4. Arquitectura objetivo

### 4.1 Skills (una suite en lugar de una sola)

```
.claude/skills/
  blender-cinema/      # núcleo actual (motor, plates, packs). Sigue siendo la puerta de entrada
  blender-director/    # NUEVO: proceso por etapas, gates, variantes, project.json
  blender-lookdev/     # NUEVO: biblioteca de looks, exploración y hojas de contactos
  blender-critic/      # NUEVO: métricas, comparación con referencia, informe
  blender-motion/      # NUEVO: física, rigs, sonido desde el movimiento
```

Cada skill es chica y se carga por separado: `blender-director` llama a las otras. El
`description` de cada una se escribe para que se active con los pedidos correctos sin pisarse con
las demás.

### 4.2 Paquete Python compartido

Mover la lógica común de `scripts/` a un paquete `cinemaforge/` (instalable con `uv`), y dejar los
scripts como CLIs finos que lo usan. Esto evita copiar y pegar entre skills y permite testear sin
Blender las partes que no lo necesitan.

```
cinemaforge/
  project.py     # lee y escribe project.json, avanza etapas, valida gates
  stages/        # reference, blockout, proxy, lookdev, build, animate, render, pack
  looks/         # esquema de look, aplicar look, mezclar looks
  critic/        # métricas de imagen, comparación con referencia, puntaje
  motion/        # simulación de partículas, dron, vehículo, ruido de operador
  sound/         # datos de movimiento → mezcla
  bpyutil/       # helpers seguros para bpy (nodos por tipo, enums leídos, no hardcodeados)
```

### 4.3 Estado del proyecto: `project.json`

Un solo archivo de verdad por proyecto, validado con un schema:

```json
{
  "id": "nocturno-puerto",
  "stage": "lookdev",
  "reference": {"images": ["ref/01.jpg"], "north": "puerto industrial, lluvia, sodio vs. LED frío"},
  "blockout": {"file": "versions/blockout_v03.blend", "approved": "2026-12-10"},
  "looks": {
    "candidates": ["sodio_lluvia", "hora_azul", "niebla_densa", "contraluz_duro"],
    "sheet": "lookdev/sheet_v01.jpg",
    "picked": "sodio_lluvia",
    "why": "más contraste de valor; la hora azul se ve plana"
  },
  "scores": {"lookdev/sodio_lluvia.jpg": {"generic": 0.31, "ref_match": 0.72}},
  "history": [{"stage": "proxy", "decision": "cambiar el héroe: grúa en vez de barco", "date": "2026-12-11"}]
}
```

### 4.4 Las etapas nuevas (el flujo Director)

```
0 referencia → 1 blockout gris → 2 proxies → 3 exploración de looks → 4 construcción
→ 5 animación → 6 render o pack para modelo de video → 7 crítica final → 8 entrega
```

| Etapa | Script | Sale | Gate (lo aprueba el humano) |
|---|---|---|---|
| 0 Referencia | `reference.py` | `ref/`, una paleta extraída, el "norte" escrito | ¿Esto es lo que querés? |
| 1 Blockout | `blockout.py` | 3 composiciones en gris + hoja de contactos | Elegir composición y lente |
| 2 Proxies | `proxy.py` | Volúmenes y assets de prueba a escala real | ¿Lee la silueta? ¿La escala es creíble? |
| 3 Looks | `lookdev_variants.py` | 4 looks sobre la misma cámara + hoja de contactos + puntajes | Elegir un look (o mezclar dos) |
| 4 Construcción | `build.py` (+ `asset_swap.py`) | Proxy → asset real, materiales, imperfecciones | Comparación lado a lado con la referencia |
| 5 Animación | `move.py` / `motion/` | Movimiento horneado o físico | Revisión de timing con un preview en clay |
| 6 Render / pack | lo existente | Plates, guide, packs o secuencia | Lint actual (G3) |
| 7 Crítica | `critic.py` | Informe de genericidad y de parecido con la referencia | Pasa el umbral o vuelve a la etapa 3 o 4 |
| 8 Entrega | lo existente | Pack o película | G4 |

**Modo rápido:** `forge.py` sigue existiendo para quien quiere un plate en un minuto. El modo
Director es opt-in (`forge.py --director` o la skill `blender-director`).

## 5. Fases y versiones

Las estimaciones son para una persona trabajando con Claude Code a tiempo parcial (unas 15 a 20 h
por semana). Cada fase termina con una versión publicada, un video o post y una pieza en el showcase.

### Fase 0: Fundaciones (v1.6.x, 1 a 2 semanas)

- [x] Paquete `cinemaforge/` con `project.py` y el schema de `project.json`; tests sin Blender.
- [ ] Migrar 3 o 4 helpers compartidos (búsqueda de Blender, errores de CLI, framing) al paquete.
- [x] `contact_sheet.py`: N imágenes → una hoja con etiquetas (se usa en todas las etapas).
- [x] Decidir los nombres definitivos de las skills y escribir sus `description`.
- **Listo cuando:** `pytest` pasa, los CLIs actuales funcionan igual (los tests de `forge` siguen en verde).

### Fase 1: Director mínimo (v1.7, 3 a 4 semanas) ← el golpe de efecto

- [x] `reference.py`: imágenes o un "norte" de texto → paleta dominante, rango de valores y temperatura.
- [x] `blockout.py`: 3 composiciones en gris (lente, altura y regla de tercios distintas) desde el brief.
- [x] `lookdev_variants.py`: 4 looks sobre la misma cámara, a baja calidad, con una hoja de contactos.
- [x] Biblioteca inicial de looks: 8 looks como JSON (luz, mundo, niebla, exposición, lente).
- [x] Skill `blender-director` con los gates y las preguntas que hace en cada uno.
- [ ] Video: "le pedí lo mismo que en el post viral, pero por etapas" (responde al comentario de edgymundo).
- **Listo cuando:** de una idea a un look elegido en menos de 15 minutos en una laptop, con 3 o más
  decisiones humanas registradas en `project.json`.

### Fase 2: Assets de prueba y reemplazo (v1.8, 3 semanas)

- [ ] `proxy.py`: volúmenes primitivos con la escala real del objeto (tabla de tamaños de referencia).
- [x] `asset_swap.py`: reemplazar un proxy por un asset real conservando la posición, la escala, la
      orientación y el contacto con el suelo.
- [x] Política de assets generados: imagen a 3D solo como proxy o en planos lejanos; avisar si un
      modelo generado ocupa más del 15 % del cuadro.
- [x] `CREDITS.md` automático en cada cambio de asset.
- [ ] Guía para el caso de achwan_28: "por qué tu malla de Gemini se ve pobre y qué hacer".
- **Listo cuando:** una escena pasa de proxies a assets reales con un comando, sin objetos flotando
  (test de contacto con el suelo).

### Fase 3: El crítico (v1.9, 3 a 4 semanas)

- [x] Métricas sin IA: contraste de valor por capa, variedad de la paleta, legibilidad de la silueta
      (con la máscara), regla de tercios y espacio negativo, separación de profundidad.
- [x] Parecido con la referencia: distancia de paleta, histograma de valores e imágenes lado a lado.
- [ ] Puntaje de genericidad de 0 a 1 con umbrales calibrados sobre 30 imágenes "genéricas" y 30 "con
      intención" etiquetadas a mano.
- [ ] Revisión con visión: Claude mira la hoja de contactos y escribe 3 problemas concretos y
      accionables (no adjetivos).
- [ ] Bucle automático: si el puntaje no pasa el umbral, vuelve a la etapa 3 con un cambio concreto.
- **Listo cuando:** en una prueba a ciegas con 5 personas, las imágenes con el crítico ganan a las de
  v1.6 en al menos el 70 % de las comparaciones.

### Fase 4: Movimiento y sonido (v2.0, 4 a 5 semanas)

- [ ] `motion/particle.py`: masa puntual con gravedad y arrastre; búsqueda de tiempos de paso.
- [x] `motion.py` (dron): orientación desde la aceleración más la gravedad; hélices con el
      acelerador. Faltan los trucos (flip, roll).
- [x] `motion.py` (vehículo): el auto sigue una curva con límites de velocidad, frenado y
      aceleración lateral; las ruedas giran según la distancia y las delanteras doblan; el cuerpo
      cabecea y se inclina (rig propio, sin add-ons). Falta el rebote de suspensión.
- [x] Vibración de cámara propia y determinista (trípode, mano, hombro, vehículo) y cámara que
      se queda, sigue o persigue con un resorte críticamente amortiguado (sin Shakify).
- [x] `sound.py`: distancia, velocidad radial y lado → volumen, Doppler y paneo; whoosh en el
      paso más cercano; mezcla a −14 LUFS.
- [x] Preview en gris con sonido de cada variante antes del render (etapa `animate`).
- **Listo cuando:** un plano de dron y uno de auto salen de un brief con sonido sincronizado, sin
  keyframes a mano.

### Fase 5: Biblioteca y arquetipos (v2.1, continuo, 4 semanas para el primer lote)

- [ ] 15 arquetipos de escena (hoy hay 5): ciudad nocturna, bosque, desierto, interior industrial,
      submarino, nieve, mercado, estación, etc.
- [ ] 30 looks documentados con una imagen de ejemplo, cuándo usarlos y cuándo no.
- [ ] Looks inspirados en principios (relación key/fill, temperatura, densidad atmosférica), nunca
      copiando cuadros de películas con derechos.
- [ ] Pase de imperfecciones opcional: suciedad en las bases, desgaste de bordes, charcos, neblina.

### Fase 6: Modo película (v2.5, 5 a 6 semanas)

- [ ] Validador de continuidad entre planos: eje de 180°, dirección de la luz, hora, posición del héroe.
- [ ] Exportar el corte a Resolve con marcadores (está en el ROADMAP actual).
- [ ] Render distribuido con un manifiesto de frames (está en el ROADMAP actual).
- [ ] `--dry-run` en todo el pipeline (está en el ROADMAP actual).
- [ ] Animática automática: hojas de contactos y timing → un video previo con sonido temporal.

### Fase 7: Ecosistema (v3.0, continuo)

- [ ] Packs de looks y arquetipos de la comunidad, con un formato y un lint propios.
- [ ] Galería web en `docs/` con filtros por look, arquetipo y modelo de video.
- [ ] Retos mensuales ("mismo brief, tu look") con un hilo de resultados.
- [ ] Plugin de Claude Code que instala la suite con un comando.

## 6. Plan de contenido (crece junto con el código)

| Fase | Pieza | Gancho |
|---|---|---|
| 1 | Reel: "4 looks en 10 minutos" | Responde directo al comentario de 22 likes |
| 1 | Hilo: "por qué la IA te da ciudades genéricas" | El problema, sin vender |
| 2 | Video: "proxy → real" con un timelapse | Útil para la gente que genera mallas con IA |
| 3 | Experimento a ciegas v1.6 vs v1.9 | Datos, no promesas |
| 4 | Plano de dron con sonido desde el movimiento | Comparable con el contenido de mromidev, pero reproducible |
| 6 | Corto de 60 s hecho de punta a punta | La pieza estrella del showcase |

Cada pieza termina con el link al repo y con el comando exacto para reproducirla.

## 7. Métricas

| Métrica | Cómo se mide | Meta a 6 meses |
|---|---|---|
| Tiempo hasta el primer look elegido | Registro en `project.json` | < 15 min |
| Proyectos que pasan el crítico al primer intento | Informes del crítico | > 50 % |
| Preferencia en la prueba a ciegas | 5 a 10 personas, A/B | > 70 % frente a v1.6 |
| Piezas en el showcase | Carpeta `showcase/` | 15 (hoy 4) |
| Piezas de la comunidad | Issues con la plantilla "show and tell" | 20 |
| Tests | CI | Cada script nuevo con su test y un smoke render |

## 8. Riesgos y cómo cubrirlos

| Riesgo | Mitigación |
|---|---|
| Querer hacer todo a la vez | Una fase por vez; no empezar la siguiente sin publicar la anterior |
| Cambios en la API de Blender | Matriz de CI 4.2, 4.5 y 5.x (ya existe); nodos por tipo, enums leídos |
| Los catálogos de los modelos de video cambian | Fecha de verificación en cada preset (ya se hace con Higgsfield) |
| Licencias de las referencias y los assets | Las referencias se quedan en local y no se suben; `CREDITS.md` obligatorio |
| Costo en tokens de Claude | Las variantes se renderizan headless y se revisan como hoja de contactos (1 imagen, no 4) |
| El crítico premia un solo estilo | Calibrarlo con ejemplos variados; que el puntaje informe y el humano decida |
| Agotarse trabajando solo | Ciclos de 2 semanas, cada uno con algo publicable; issues "good first issue" para sumar gente |

## 9. Cómo trabajar cada fase con Claude Code

1. Abrir un issue por fase con la checklist de arriba.
2. Por cada tarea: brainstorming → plan de implementación → TDD → revisión → PR chico.
3. Un PR por script nuevo, con test, una entrada en el CHANGELOG y la sección del `SKILL.md`.
4. Al cerrar la fase: versión con tag, pieza en el showcase y contenido publicado.

## 10. Próximos 14 días

| Día | Tarea |
|---|---|
| 1 a 2 | Crear `cinemaforge/` y `project.py` con el schema y sus tests |
| 3 | `contact_sheet.py` y su test |
| 4 a 5 | 8 looks como JSON y `apply_look` (extender `apply_preset.py`) |
| 6 a 8 | `lookdev_variants.py`: 4 looks, la misma cámara, EEVEE, la hoja de contactos |
| 9 a 10 | `blockout.py`: 3 composiciones en gris |
| 11 | `reference.py`: paleta y valores desde imágenes |
| 12 | Skill `blender-director` con los gates |
| 13 | Prueba completa con un brief real y la corrección de lo que falle |
| 14 | Grabar el reel "4 looks en 10 minutos" y publicar la v1.7.0-beta |

---

*Este plan es un documento vivo: actualizarlo al cerrar cada fase, con lo que funcionó, lo que no y
lo que cambió de prioridad.*
