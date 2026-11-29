# Contributing

1. Fork and branch `feat/something`.
2. `make doctor` green.
3. `ruff check .`, `ruff format --check .` and `pytest -q` clean.
4. `skills-ref validate .claude/skills/blender-cinema` without errors.
5. `bash .claude/skills/blender-cinema/scripts/selfcheck.sh` passes.
6. One change, one commit. Conventional Commits, in English.
7. A PR with what changes, how it was verified, and a before/after frame if it touches look or light.

Do not add non-stdlib dependencies unless it is impossible to avoid.
