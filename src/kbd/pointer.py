# Mouse command text of POST /api/mouse.

_BUTTONS = {"left": 1, "right": 2, "middle": 4}
_MAX = 10000  # per command; bounds the time one request takes


def _int(token):
    value = int(token)
    if not -_MAX <= value <= _MAX:
        raise ValueError("value out of range: " + token)
    return value


def parse_mouse(text, buttons=0):
    # "move 40 -10 click left scroll -3" -> list of mouse reports
    # (buttons, dx, dy, wheel), starting from the given button state.
    # Raises ValueError.
    steps = []
    tokens = text.split()
    i = 0
    while i < len(tokens):
        cmd = tokens[i].lower()
        try:
            if cmd == "move":
                steps.append((buttons, _int(tokens[i + 1]), _int(tokens[i + 2]), 0))
                i += 3
            elif cmd == "scroll":
                steps.append((buttons, 0, 0, _int(tokens[i + 1])))
                i += 2
            elif cmd in ("click", "press", "release"):
                bit = _BUTTONS[tokens[i + 1].lower()]
                if cmd != "release":
                    buttons |= bit
                    steps.append((buttons, 0, 0, 0))
                if cmd != "press":
                    buttons &= ~bit
                    steps.append((buttons, 0, 0, 0))
                i += 2
            else:
                raise ValueError("unknown command " + tokens[i])
        except IndexError:
            raise ValueError("missing argument for " + cmd)
        except KeyError:
            raise ValueError("unknown button " + tokens[i + 1])
    return steps
