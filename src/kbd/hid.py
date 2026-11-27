# USB HID keyboard (boot protocol capable) and optional mouse on top of
# micropython-lib's usb-device-keyboard / usb-device-hid.

import asyncio
import time

import usb.device
from usb.device.hid import HIDInterface
from usb.device.keyboard import KeyboardInterface

from . import NotConnected

_TIMEOUT_MS = 1000  # host does not fetch a report: treat as not connected


def start(cfg):
    # Sets up the USB device; returns (Keyboard, Mouse or None).
    kbd = Keyboard()
    mouse = Mouse() if cfg.USB_MOUSE else None
    itfs = [kbd._itf]
    if mouse:
        itfs.append(mouse._itf)
    for itf in itfs:
        itf.interval_ms = cfg.USB_POLL_MS
    usb.device.get().init(
        *itfs,
        builtin_driver=cfg.USB_CDC,
        manufacturer_str=cfg.USB_MANUFACTURER,
        product_str=cfg.USB_PRODUCT,
        id_vendor=cfg.USB_VID,
        id_product=cfg.USB_PID,
    )
    return kbd, mouse


async def _ready(itf):
    # Wait until the previous report was fetched by the host.
    start = time.ticks_ms()
    while itf.busy():
        if time.ticks_diff(time.ticks_ms(), start) > _TIMEOUT_MS:
            raise NotConnected
        await asyncio.sleep_ms(1)
    if not itf.is_open():
        raise NotConnected


class _KeyboardInterface(KeyboardInterface):
    leds = 0

    def on_led_update(self, led_mask):
        self.leds = led_mask


class Keyboard:
    def __init__(self):
        self._itf = _KeyboardInterface()
        # Serialises writers; hold it for a sequence that must not be
        # interleaved with keys from another source.
        self.lock = asyncio.Lock()

    @property
    def connected(self):
        return self._itf.is_open()

    @property
    def leds(self):
        # Bit 0 Num Lock, bit 1 Caps Lock, bit 2 Scroll Lock.
        return self._itf.leds

    async def send(self, events):
        # Press and release each (modifier bits, usage) event; returns the
        # number of events sent. The caller holds self.lock.
        n = 0
        for mods, usage in events:
            keys = []
            if mods:
                keys.append(-mods)  # the library takes modifiers negated
            if usage:
                keys.append(usage)
            await self._report(keys)
            await self._report(())
            n += 1
        return n

    async def _report(self, keys):
        await _ready(self._itf)
        if not self._itf.send_keys(keys, 0):
            raise NotConnected


# Boot protocol compatible mouse: 3 buttons, relative X, Y and wheel.
# fmt: off
_MOUSE_REPORT_DESC = (
    b"\x05\x01"  # Usage Page (Generic Desktop)
    b"\x09\x02"  # Usage (Mouse)
    b"\xA1\x01"  # Collection (Application)
    b"\x09\x01"  #   Usage (Pointer)
    b"\xA1\x00"  #   Collection (Physical)
    b"\x05\x09"  #     Usage Page (Buttons)
    b"\x19\x01"  #     Usage Minimum (1)
    b"\x29\x03"  #     Usage Maximum (3)
    b"\x15\x00"  #     Logical Minimum (0)
    b"\x25\x01"  #     Logical Maximum (1)
    b"\x95\x03"  #     Report Count (3)
    b"\x75\x01"  #     Report Size (1)
    b"\x81\x02"  #     Input (Data, Variable, Absolute): buttons
    b"\x95\x01"  #     Report Count (1)
    b"\x75\x05"  #     Report Size (5)
    b"\x81\x01"  #     Input (Constant): padding
    b"\x05\x01"  #     Usage Page (Generic Desktop)
    b"\x09\x30"  #     Usage (X)
    b"\x09\x31"  #     Usage (Y)
    b"\x09\x38"  #     Usage (Wheel)
    b"\x15\x81"  #     Logical Minimum (-127)
    b"\x25\x7F"  #     Logical Maximum (127)
    b"\x75\x08"  #     Report Size (8)
    b"\x95\x03"  #     Report Count (3)
    b"\x81\x06"  #     Input (Data, Variable, Relative): X, Y, wheel
    b"\xC0"      #   End Collection
    b"\xC0"      # End Collection
)
# fmt: on

_PROTOCOL_MOUSE = 2


class _MouseInterface(HIDInterface):
    def __init__(self):
        super().__init__(_MOUSE_REPORT_DESC, protocol=_PROTOCOL_MOUSE, interface_str="Mouse")

    def desc_cfg(self, desc, itf_num, ep_num, strs):
        # The base class reuses self.protocol for the boot/report protocol
        # state and overwrites it here. The descriptor is built in two
        # passes, so without this the second pass would advertise protocol 1
        # (keyboard).
        self.protocol = _PROTOCOL_MOUSE
        super().desc_cfg(desc, itf_num, ep_num, strs)


class Mouse:
    def __init__(self):
        self._itf = _MouseInterface()
        self._buf = bytearray(4)
        self.buttons = 0  # buttons held: bit 0 left, bit 1 right, bit 2 middle
        self.lock = asyncio.Lock()

    async def send(self, buttons, dx=0, dy=0, wheel=0):
        # Report the button state and a relative movement, split into as many
        # reports as the 8-bit range requires; returns their number. The
        # caller holds self.lock.
        buf = self._buf
        n = 0
        while True:
            x = max(-127, min(127, dx))
            y = max(-127, min(127, dy))
            w = max(-127, min(127, wheel))
            await _ready(self._itf)
            buf[0] = buttons
            buf[1] = x & 0xFF
            buf[2] = y & 0xFF
            buf[3] = w & 0xFF
            if not self._itf.send_report(buf, 0):
                raise NotConnected
            self.buttons = buttons
            n += 1
            dx -= x
            dy -= y
            wheel -= w
            if not (dx or dy or wheel):
                return n
