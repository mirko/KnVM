# Serial front end: every byte received is typed.

import asyncio
import sys

from . import NotConnected
from .term import Terminal

_ESC_TIMEOUT = 0.05  # s; a lone ESC followed by this pause is the Escape key


async def run(kbd, cfg):
    if cfg.UART is None:
        # Console; the binary stream does not translate CR. It blocks until
        # all requested bytes arrived, hence single-byte reads.
        stream = sys.stdin.buffer
        out = sys.stdout.buffer
        chunk = 1
    else:
        from machine import UART, Pin

        uart = dict(cfg.UART)
        if "rx" in uart:
            # Nothing connected: the line must read as idle, not as noise
            # that would be typed.
            Pin(uart["rx"], Pin.IN, Pin.PULL_UP)
        stream = out = UART(uart.pop("id"), rxbuf=2048, timeout=0, **uart)
        chunk = 64
    reader = asyncio.StreamReader(stream)
    term = Terminal(cfg.LAYOUT)
    one = bytearray(1)
    while True:
        try:
            if term.pending:
                data = await asyncio.wait_for(reader.read(chunk), _ESC_TIMEOUT)
            else:
                data = await reader.read(chunk)
        except asyncio.TimeoutError:
            await _send(kbd, term.flush())
            continue
        for b in data:
            if cfg.SERIAL_ECHO and not term.in_escape:
                if b == 0x0D:
                    out.write(b"\r\n")
                elif b == 0x08 or b == 0x7F:
                    out.write(b"\b \b")
                elif b >= 0x20:
                    one[0] = b
                    out.write(one)
            one[0] = b
            await _send(kbd, term.feed(one))


async def _send(kbd, events):
    try:
        async with kbd.lock:
            await kbd.send(events)
    except NotConnected:
        pass  # no feedback channel towards the sender: drop
