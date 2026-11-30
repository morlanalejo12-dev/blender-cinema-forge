import importlib.util
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / ".claude/skills/blender-cinema/scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


fr = _load("framing")
doctor = _load("doctor")


def test_vertical_sensor_is_width_scaled_by_aspect():
    assert fr.vertical_sensor(36, 1920, 1080) == 20.25


def test_distance_for_framing():
    assert abs(fr.distance_for_framing(0.25, 85, 0.72, 36, 1920, 1080) - 1.4575) < 0.001


def test_fov_deg():
    assert abs(fr.fov_deg(36, 50) - 39.5978) < 0.001


def test_dolly_zoom_lens():
    assert fr.dolly_zoom_lens(50, 4, 2) == 25.0


def test_forced_perspective_exaggeration():
    assert abs(fr.forced_perspective_exaggeration(10, 1) - 1.1111) < 0.0001


def test_lens_and_fov_round_trip():
    assert abs(fr.lens_for_fov(36, fr.fov_deg(36, 85)) - 85) < 1e-9


def test_sensor_height_error_is_18_5_percent():
    # Using sensor_height (24) instead of the real vertical sensor (20.25) frames 18.5% bigger.
    assert abs(24 / fr.vertical_sensor(36, 1920, 1080) - 1.185) < 0.001


def test_backend_choice():
    assert doctor.pick_backend("official", (5, 0))[0] == "BLOCKER"
    assert doctor.pick_backend("official", (5, 2))[1] == "official"
    assert doctor.pick_backend("auto", (4, 5))[1] == "ahujasid"
    assert doctor.pick_backend("auto", (5, 2))[1] == "ahujasid"
    assert doctor.pick_backend("nope", (5, 2))[0] == "BLOCKER"


def test_portrait_auto_fit():
    # AUTO fit: the 36 mm sensor spans the longer side, so a 9:16 frame is 36 mm tall
    assert fr.vertical_sensor(36, 1080, 1920) == 36
    assert fr.horizontal_sensor(36, 1080, 1920) == 20.25
    assert fr.horizontal_sensor(36, 1920, 1080) == 36
    assert fr.distance_for_framing(0.9, 50, 0.5, 36, 1080, 1920) == 2.5
