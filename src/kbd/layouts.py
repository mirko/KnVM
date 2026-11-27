# Keyboard layouts: character -> (modifier bits, HID usage).

# Modifier bits of the HID keyboard report.
CTRL = 0x01
SHIFT = 0x02
ALT = 0x04
GUI = 0x08
ALTGR = 0x40  # right Alt


def _layout(layers, dead=""):
    # layers: (modifiers, first usage, characters on consecutive usages);
    # "\0" marks a usage without a character in that layer.
    # dead: characters produced by dead keys, typed as key + space.
    table = {}
    for mods, usage, chars in layers:
        for c in chars:
            if c != "\0" and c not in table:
                table[c] = (mods, usage)
            usage += 1
    return table, dead


LAYOUTS = {
    "us": _layout(
        (
            (0, 0x04, "abcdefghijklmnopqrstuvwxyz1234567890"),
            (0, 0x2C, " -=[]\\\0;'`,./"),
            (SHIFT, 0x04, "ABCDEFGHIJKLMNOPQRSTUVWXYZ!@#$%^&*()"),
            (SHIFT, 0x2D, '_+{}|\0:"~<>?'),
        )
    ),
    "de": _layout(
        (
            (0, 0x04, "abcdefghijklmnopqrstuvwxzy1234567890"),
            (0, 0x2C, " ß´ü+\0#öä^,.-"),
            (0, 0x64, "<"),
            (SHIFT, 0x04, 'ABCDEFGHIJKLMNOPQRSTUVWXZY!"§$%&/()='),
            (SHIFT, 0x2D, "?`Ü*\0'ÖÄ°;:_"),
            (SHIFT, 0x64, ">"),
            (ALTGR, 0x08, "€"),
            (ALTGR, 0x10, "µ"),
            (ALTGR, 0x14, "@"),
            (ALTGR, 0x1F, "²³\0\0\0{[]}"),
            (ALTGR, 0x2D, "\\"),
            (ALTGR, 0x30, "~"),
            (ALTGR, 0x64, "|"),
        ),
        dead="^´`",
    ),
}
