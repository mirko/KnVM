import pytest

from kbd.layouts import ALT, ALTGR, CTRL, GUI, LAYOUTS, SHIFT
from kbd.term import Terminal, parse_chords


def keys(data, layout="us"):
    term = Terminal(layout)
    if isinstance(data, str):
        data = data.encode()
    return list(term.feed(data)) + list(term.flush())


def test_us_text():
    assert keys("aZ1! ") == [(0, 0x04), (SHIFT, 0x1D), (0, 0x1E), (SHIFT, 0x1E), (0, 0x2C)]
    assert keys("-_=+[{]}\\|;:'\"`~,<.>/?") == [
        (m, u) for u in (0x2D, 0x2E, 0x2F, 0x30, 0x31, 0x33, 0x34, 0x35, 0x36, 0x37, 0x38)
        for m in (0, SHIFT)
    ]


def test_us_covers_printable_ascii():
    table = LAYOUTS["us"][0]
    assert all(chr(c) in table for c in range(0x20, 0x7F))


def test_de_covers_printable_ascii_and_umlauts():
    table = LAYOUTS["de"][0]
    assert all(c in table for c in map(chr, range(0x20, 0x7F)))
    assert all(c in table for c in "äöüÄÖÜß€§°")


def test_de_text():
    assert keys("yzYZ", "de") == [(0, 0x1D), (0, 0x1C), (SHIFT, 0x1D), (SHIFT, 0x1C)]
    assert keys("@{}\\|~<>#'", "de") == [
        (ALTGR, 0x14), (ALTGR, 0x24), (ALTGR, 0x27), (ALTGR, 0x2D), (ALTGR, 0x64),
        (ALTGR, 0x30), (0, 0x64), (SHIFT, 0x64), (0, 0x32), (SHIFT, 0x32),
    ]
    assert keys("äÖß€", "de") == [(0, 0x34), (SHIFT, 0x33), (0, 0x2D), (ALTGR, 0x08)]


def test_de_dead_keys_are_followed_by_space():
    assert keys("^`", "de") == [(0, 0x35), (0, 0x2C), (SHIFT, 0x2E), (0, 0x2C)]


def test_control_characters():
    assert keys(b"\r") == [(0, 0x28)]
    assert keys(b"\n") == [(0, 0x28)]
    assert keys(b"\r\n\r\n") == [(0, 0x28)] * 2
    assert keys(b"\n\n") == [(0, 0x28)] * 2
    assert keys(b"\t\x7f\x08") == [(0, 0x2B), (0, 0x2A), (0, 0x2A)]
    assert keys(b"\x03\x1a\x00") == [(CTRL, 0x06), (CTRL, 0x1D), (CTRL, 0x2C)]
    assert keys(b"\x1d") == [(CTRL, 0x30)]  # Ctrl-]


def test_ctrl_letter_follows_layout():
    assert keys(b"\x1a", "de") == [(CTRL, 0x1C)]  # Ctrl-Z: the key labelled Z


def test_escape_key_and_alt():
    assert keys(b"\x1b") == [(0, 0x29)]
    assert keys(b"\x1b\x1b") == [(0, 0x29), (0, 0x29)]
    assert keys(b"\x1bx") == [(ALT, 0x1B)]
    assert keys(b"\x1b\x7f") == [(ALT, 0x2A)]
    assert keys(b"\x1b\x03") == [(ALT | CTRL, 0x06)]


def test_cursor_and_function_keys():
    assert keys(b"\x1b[A\x1b[B\x1b[C\x1b[D") == [(0, 0x52), (0, 0x51), (0, 0x4F), (0, 0x50)]
    assert keys(b"\x1bOA\x1bOP\x1bOS") == [(0, 0x52), (0, 0x3A), (0, 0x3D)]
    assert keys(b"\x1b[H\x1b[F\x1b[1~\x1b[4~") == [(0, 0x4A), (0, 0x4D), (0, 0x4A), (0, 0x4D)]
    assert keys(b"\x1b[2~\x1b[3~\x1b[5~\x1b[6~") == [(0, 0x49), (0, 0x4C), (0, 0x4B), (0, 0x4E)]
    assert keys(b"\x1b[11~\x1b[15~\x1b[17~\x1b[21~\x1b[23~\x1b[24~") == [
        (0, 0x3A), (0, 0x3E), (0, 0x3F), (0, 0x43), (0, 0x44), (0, 0x45)]


def test_modified_keys():
    assert keys(b"\x1b[1;5A") == [(CTRL, 0x52)]
    assert keys(b"\x1b[3;2~") == [(SHIFT, 0x4C)]
    assert keys(b"\x1b[1;8P") == [(SHIFT | ALT | CTRL, 0x3A)]
    assert keys(b"\x1b[1;9D") == [(GUI, 0x50)]
    assert keys(b"\x1b[Z") == [(SHIFT, 0x2B)]


def test_unknown_sequences_are_dropped():
    assert keys(b"\x1b[200~a\x1b[?25hb\x1b[99Xc") == [(0, 0x04), (0, 0x05), (0, 0x06)]


def test_split_input():
    term = Terminal("de")
    out = []
    for b in "ä\x1b[1;5A".encode():
        out += term.feed(bytes((b,)))
    assert out == [(0, 0x34), (CTRL, 0x52)]
    assert not term.pending


def test_pending_and_flush():
    term = Terminal("us")
    assert list(term.feed(b"\x1b")) == [] and term.pending and term.in_escape
    assert list(term.flush()) == [(0, 0x29)] and not term.pending
    assert list(term.feed(b"\x1b[1")) == []
    assert list(term.flush()) == [] and not term.pending


def test_unmapped_and_invalid_input_is_counted_or_ignored():
    term = Terminal("us")
    assert list(term.feed("ä☃a".encode())) == [(0, 0x04)]
    assert term.dropped == 2
    assert keys(b"\xff\xc3a\xf4\x90\x80\x80b") == [(0, 0x04), (0, 0x05)]


def test_unknown_layout():
    with pytest.raises(KeyError):
        Terminal("xx")


def test_chords():
    assert parse_chords("ctrl+alt+delete gui+r", "us") == [(CTRL | ALT, 0x4C), (GUI, 0x15)]
    assert parse_chords("F1 f12 Enter gui", "us") == [(0, 0x3A), (0, 0x45), (0, 0x28), (GUI, 0)]
    assert parse_chords("ctrl+C ctrl+{", "de") == [(CTRL | SHIFT, 0x06), (CTRL | ALTGR, 0x24)]
    assert parse_chords("+ ctrl++ 0x64 f", "us") == [(SHIFT, 0x2E), (CTRL | SHIFT, 0x2E), (0, 0x64), (0, 0x09)]
    assert parse_chords("", "us") == []


@pytest.mark.parametrize("text", ["foo", "a+b", "ctrl+", "0x66", "0x0", "0xzz", "f13"])
def test_bad_chords(text):
    with pytest.raises(ValueError):
        parse_chords(text, "us")
