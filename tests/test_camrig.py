import math
import pathlib
import sys

sys.path.insert(
    0, str(pathlib.Path(__file__).resolve().parents[1] / ".claude/skills/blender-cinema/scripts")
)
import camrig  # noqa: E402
from camrig import Beat  # noqa: E402


def moving(t):  # a subject running along +Y at 4 m/s
    return (0.0, 4.0 * t, 0.0)


def test_beats_hit_exactly():
    beats = [
        Beat(0, (moving, (0, -10, 2)), (moving, (0, 0, 1)), 24),
        Beat(3, (moving, (-5, 0, 1)), (moving, (0, 0, 1)), 35),
    ]
    pos, d, lens = camrig.solve(beats, 3.0)
    assert pos == (-5.0, 12.0, 1.0) and lens == 35
    assert abs(d[0] - 1.0) < 1e-9  # looks along +X at the subject


def test_no_lag_between_beats():
    """Same offset on both beats: the camera rides with the subject, never behind it."""
    beats = [
        Beat(0, (moving, (3, 0, 1)), (moving, (0, 0, 1)), 30),
        Beat(4, (moving, (3, 0, 1)), (moving, (0, 0, 1)), 30),
    ]
    for t in (0.5, 1.7, 2.9):
        pos, _, _ = camrig.solve(beats, t)
        assert pos == (3.0, 4.0 * t, 1.0)


def test_slerp_spreads_the_turn():
    """Near target to far target: the view turns evenly, no whip at the start."""
    beats = [
        Beat(0, (None, (0, 0, 1)), (None, (4, 0, 1)), 24),  # 4 m to the right
        Beat(3, (None, (0, 0, 1)), (None, (0, 100, 1)), 24),  # 100 m ahead: a 90 degree turn
    ]
    worst = camrig.turn_rate(beats, 24, 0, 3)
    # 90 degrees over 72 frames with smoothstep peaks at 1.5x the average (1.25 deg/frame)
    assert worst < 2.0


def test_ease_and_slerp_bounds():
    assert camrig.ease(-1) == 0 and camrig.ease(2) == 1 and camrig.ease(0.5) == 0.5
    v = camrig.slerp((1, 0, 0), (0, 1, 0), 0.5)
    assert abs(math.hypot(*v) - 1) < 1e-9 and abs(v[0] - v[1]) < 1e-9


def test_path_hits_waypoints_and_holds_ends():
    at = camrig.path([(0, (0, 0, 0)), (2, (10, 0, 0)), (4, (10, 10, 0))])
    assert at(-1) == (0, 0, 0) and at(5) == (10, 10, 0)
    assert at(2) == (10.0, 0.0, 0.0) and at(3) == (10.0, 5.0, 0.0)
    assert at(0.5)[0] < 2.5  # eased: slow out of the first waypoint


def test_bake_keys_every_frame_by_default():
    import inspect

    assert inspect.signature(camrig.bake).parameters["step"].default == 1
