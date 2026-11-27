SHELL := /bin/bash
.PHONY: doctor new plan validate render encode qc selfcheck all clean

doctor:
	python3 .claude/skills/blender-cinema/scripts/doctor.py --strict

plan:
	python3 .claude/skills/blender-cinema/scripts/plan.py shotlist.json

new:
	python3 .claude/skills/blender-cinema/scripts/new_project.py --brief project.json --shots shotlist.json --out .

validate:
	blender -b scene.blend -P .claude/skills/blender-cinema/scripts/validate_scene.py -- --json qc/scene.json --final

render:
	blender -b scene.blend -P .claude/skills/blender-cinema/scripts/render_sequence.py -- --out renders/S010 --shot S010

encode:
	python3 .claude/skills/blender-cinema/scripts/encode_delivery.py --frames renders/S010 --audio audio/mix.wav --out dist --name film

qc:
	python3 .claude/skills/blender-cinema/scripts/qc_report.py --video dist/film.mp4 --expect-fps 24

selfcheck:
	bash .claude/skills/blender-cinema/scripts/selfcheck.sh

all: doctor plan validate render encode qc

clean:
	rm -rf renders/* qc/* dist/*
