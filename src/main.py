import time

import config
from kbd import hid

# With UART = None the console is the typing port and Ctrl-C is a key.
console_input = config.UART is None

# Enumerate first, so the keyboard is available to the host early.
kbd, mouse = hid.start(config)

if console_input:
    # Ctrl-C on the console during this pause stops here and leaves the REPL.
    time.sleep_ms(config.BOOT_ABORT_MS)

import asyncio

import micropython

from kbd import net, serial, web


async def main():
    asyncio.create_task(serial.run(kbd, config))
    await web.create(kbd, mouse, config).start_server(host="0.0.0.0", port=config.HTTP_PORT)


addrs = net.start(config)
print("esp-hid-keyboard: layout %s, http port %d on %s" % (config.LAYOUT, config.HTTP_PORT, ", ".join(addrs)))
if console_input:
    micropython.kbd_intr(-1)  # from here on, Ctrl-C is a key
try:
    asyncio.run(main())
finally:
    micropython.kbd_intr(3)
