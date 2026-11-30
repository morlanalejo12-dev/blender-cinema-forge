# Contributing

Branch from `main` as `feat/<thing>` or `fix/<thing>`. Before you open a PR, these must pass:

```bash
python3 .claude/skills/blender-cinema/scripts/doctor.py --strict
ruff check . && ruff format --check . && pytest -q
bash .claude/skills/blender-cinema/scripts/selfcheck.sh
```

## Commits

Conventional Commits: `feat:`, `fix:`, `docs:`, `test:`, `ci:`, `chore:`. The subject is in the
imperative and under 72 characters, for example `fix: keep the mask aligned on vertical plates`.
Add a body only when the reason is not obvious from the diff, and say why, not what. One concern
per commit. No emoji and no AI attribution footer.

## Pull requests

Fill in `.github/pull_request_template.md` in plain prose. If the change touches look or light,
attach a before and after frame. If it touches a number in `move.py` or a threshold in
`plate_lint.py`, include the test that justifies it.

## Docs

Follow [`docs/STYLE.md`](docs/STYLE.md). Model fields and preset names come from public pages
only, with the source and the date you read them.

## Dependencies

Standard library and ffmpeg only. A new dependency needs a reason no few lines of code can meet.
