import pytest

from kbd.pointer import parse_mouse


def test_commands():
    assert parse_mouse("move 40 -10") == [(0, 40, -10, 0)]
    assert parse_mouse("scroll -3") == [(0, 0, 0, -3)]
    assert parse_mouse("click left") == [(1, 0, 0, 0), (0, 0, 0, 0)]
    assert parse_mouse("Click RIGHT click middle") == [(2, 0, 0, 0), (0, 0, 0, 0), (4, 0, 0, 0), (0, 0, 0, 0)]
    assert parse_mouse("") == []


def test_drag_keeps_button_state():
    assert parse_mouse("press left move 10 0 press right release left") == [
        (1, 0, 0, 0), (1, 10, 0, 0), (3, 0, 0, 0), (2, 0, 0, 0)]
    assert parse_mouse("move 1 2 release left", 1) == [(1, 1, 2, 0), (0, 0, 0, 0)]


@pytest.mark.parametrize("text", [
    "jump", "move 1", "move a b", "scroll", "click", "click top", "move 10001 0", "scroll -10001"])
def test_errors(text):
    with pytest.raises(ValueError):
        parse_mouse(text)
