# Translation of a terminal byte stream (as sent by minicom, screen, xterm,
# ...) and of key names into key events. A key event is a tuple
# (modifier bits, HID usage); usage 0 means "modifiers only".

from .layouts import LAYOUTS, CTRL, SHIFT, ALT, GUI, ALTGR

_ENTER = 0x28
_ESCAPE = 0x29
_BACKSPACE = 0x2A
_TAB = 0x2B
_SPACE = 0x2C

# Final byte of "ESC [ <final>" and "ESC O <final>".
_FINAL = {
    0x41: 0x52,  # A: up
    0x42: 0x51,  # B: down
    0x43: 0x4F,  # C: right
    0x44: 0x50,  # D: left
    0x48: 0x4A,  # H: home
    0x46: 0x4D,  # F: end
    0x50: 0x3A,  # P..S: F1..F4
    0x51: 0x3B,
    0x52: 0x3C,
    0x53: 0x3D,
}

# First parameter of "ESC [ <n> ~".
_TILDE = {
    1: 0x4A,  # home
    2: 0x49,  # insert
    3: 0x4C,  # delete
    4: 0x4D,  # end
    5: 0x4B,  # page up
    6: 0x4E,  # page down
    7: 0x4A,
    8: 0x4D,
    11: 0x3A,  # F1..F5
    12: 0x3B,
    13: 0x3C,
    14: 0x3D,
    15: 0x3E,
    17: 0x3F,  # F6..F10
    18: 0x40,
    19: 0x41,
    20: 0x42,
    21: 0x43,
    23: 0x44,  # F11, F12
    24: 0x45,
}

_GROUND = 0
_ESC = 1
_CSI = 2
_SS3 = 3
_UTF8 = 4


class Terminal:
    def __init__(self, layout):
        # Raises KeyError for an unknown layout name.
        self.table, self.dead = LAYOUTS[layout]
        self.dropped = 0  # characters without a key in the layout
        self._state = _GROUND
        self._params = ""
        self._cp = 0
        self._need = 0
        self._mods = 0
        self._cr = False

    @property
    def pending(self):
        # True while an incomplete sequence is buffered.
        return self._state != _GROUND

    @property
    def in_escape(self):
        return _ESC <= self._state <= _SS3

    def flush(self):
        # End of input (or pause): a buffered ESC was the Escape key, any
        # other incomplete sequence is discarded.
        state = self._state
        self._state = _GROUND
        return ((0, _ESCAPE),) if state == _ESC else ()

    def feed(self, data):
        # Generator of key events for the bytes in data.
        for b in data:
            state = self._state
            mods = 0
            if state == _UTF8:
                if b & 0xC0 == 0x80:
                    self._cp = self._cp << 6 | b & 0x3F
                    self._need -= 1
                    if not self._need:
                        self._state = _GROUND
                        if self._cp > 0x10FFFF:
                            self.dropped += 1
                            continue
                        yield from self._char(chr(self._cp), self._mods)
                    continue
                self._state = _GROUND  # truncated character: discard it
            elif state == _ESC:
                self._state = _GROUND
                if b == 0x5B:  # [
                    self._state = _CSI
                    self._params = ""
                    continue
                if b == 0x4F:  # O
                    self._state = _SS3
                    continue
                if b == 0x1B:
                    self._state = _ESC
                    yield (0, _ESCAPE)
                    continue
                mods = ALT  # ESC prefix: Alt + key
            elif state == _CSI:
                if 0x20 <= b <= 0x3F:  # parameter and intermediate bytes
                    if len(self._params) < 16:
                        self._params += chr(b)
                    continue
                self._state = _GROUND
                event = self._csi(b)
                if event:
                    yield event
                continue
            elif state == _SS3:
                self._state = _GROUND
                if b in _FINAL:
                    yield (0, _FINAL[b])
                continue

            cr = self._cr
            self._cr = False
            if b >= 0x80:
                if 0xC2 <= b <= 0xF4:
                    self._state = _UTF8
                    self._mods = mods
                    if b < 0xE0:
                        self._need = 1
                        self._cp = b & 0x1F
                    elif b < 0xF0:
                        self._need = 2
                        self._cp = b & 0x0F
                    else:
                        self._need = 3
                        self._cp = b & 0x07
            elif b >= 0x20 and b != 0x7F:
                yield from self._char(chr(b), mods)
            elif b == 0x1B:
                self._state = _ESC
            elif b == 0x0D:
                self._cr = True
                yield (mods, _ENTER)
            elif b == 0x0A:
                if not cr:  # CR LF is one Enter
                    yield (mods, _ENTER)
            elif b == 0x09:
                yield (mods, _TAB)
            elif b == 0x08 or b == 0x7F:
                yield (mods, _BACKSPACE)
            elif b == 0x00:
                yield (mods | CTRL, _SPACE)
            else:
                # Ctrl-A..Ctrl-Z and Ctrl-\ Ctrl-] Ctrl-^ Ctrl-_: the key
                # that carries the character in the layout, plus Ctrl.
                key = self.table.get(chr(b + (0x60 if b <= 0x1A else 0x40)))
                if key:
                    yield (mods | CTRL, key[1])
                else:
                    self.dropped += 1

    def _char(self, c, mods):
        key = self.table.get(c)
        if key is None:
            self.dropped += 1
            return
        yield (key[0] | mods, key[1])
        if c in self.dead:
            yield (0, _SPACE)

    def _csi(self, final):
        if final == 0x5A:  # Z: back tab
            return (SHIFT, _TAB)
        params = self._params.split(";")
        try:
            n = int(params[0]) if params[0] else 1
            m = int(params[1]) - 1 if len(params) > 1 else 0
        except ValueError:
            return None
        usage = _TILDE.get(n) if final == 0x7E else _FINAL.get(final)
        if usage is None:
            return None
        # xterm modifier parameter: 1 + (1 Shift | 2 Alt | 4 Ctrl | 8 Meta)
        mods = 0
        if m & 1:
            mods |= SHIFT
        if m & 2:
            mods |= ALT
        if m & 4:
            mods |= CTRL
        if m & 8:
            mods |= GUI
        return (mods, usage)


_MODIFIERS = {"ctrl": CTRL, "shift": SHIFT, "alt": ALT, "gui": GUI, "altgr": ALTGR}

_NAMES = {
    "enter": _ENTER,
    "esc": _ESCAPE,
    "backspace": _BACKSPACE,
    "tab": _TAB,
    "space": _SPACE,
    "capslock": 0x39,
    "printscreen": 0x46,
    "scrolllock": 0x47,
    "pause": 0x48,
    "insert": 0x49,
    "home": 0x4A,
    "pageup": 0x4B,
    "delete": 0x4C,
    "end": 0x4D,
    "pagedown": 0x4E,
    "right": 0x4F,
    "left": 0x50,
    "down": 0x51,
    "up": 0x52,
    "numlock": 0x53,
    "menu": 0x65,
}

_MAX_USAGE = 0x65  # limit of the boot keyboard report descriptor


def parse_chords(text, layout):
    # "ctrl+alt+delete gui+r" -> list of key events. Raises ValueError for
    # an unknown name, KeyError for an unknown layout.
    table = LAYOUTS[layout][0]
    events = []
    for chord in text.split():
        mods = usage = 0
        if chord == "+" or chord[-2:] == "++":  # the "+" key itself
            names = chord[:-1].split("+")[:-1] + ["+"]
        else:
            names = chord.split("+")
        for name in names:
            lower = name.lower()
            if lower in _MODIFIERS:
                mods |= _MODIFIERS[lower]
                continue
            if usage:
                raise ValueError("more than one key in " + chord)
            if lower in _NAMES:
                usage = _NAMES[lower]
            elif lower[:1] == "f" and lower[1:].isdigit() and 1 <= int(lower[1:]) <= 12:
                usage = 0x39 + int(lower[1:])
            elif lower[:2] == "0x":
                usage = int(lower, 16)
                if not 0 < usage <= _MAX_USAGE:
                    raise ValueError("usage out of range in " + chord)
            elif name in table:
                mods |= table[name][0]
                usage = table[name][1]
            else:
                raise ValueError("unknown key " + name)
        events.append((mods, usage))
    return events
