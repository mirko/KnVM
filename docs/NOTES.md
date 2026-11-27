# Operating notes

## Typing port and access to the MicroPython REPL

On ESP32 boards the typing port is by default the MicroPython console
(`UART = None`): UART0, the port of the board's USB-UART bridge. Ctrl-C is
then a key. The REPL, for example for mpremote, is reachable only by sending
Ctrl-C within `BOOT_ABORT_MS` after a reset, and the application start is
delayed by that time.

With a dedicated UART (`UART = dict(...)`, the default on the Pico W, whose
console is the USB serial port towards the controlled computer), Ctrl-C on
the console stops the application at any time and leaves the REPL. The
keyboard is out of operation until the next reset.

With `USB_CDC = False` the USB serial console is removed as soon as the
keyboard is set up; the REPL is then available on a UART console only.
Stock Pico firmware has no UART console, so the REPL would be unreachable
there.

## Limits

- Typing rate: 500 / `USB_POLL_MS` keys per second (62 by default).
  HTTP and WebSocket input is flow-controlled against that rate. Serial
  input is not: the UART buffers 2048 bytes (the console, if used, 260),
  and input beyond that is lost. Use `/api/text` for long texts.
- Keys are sent one at a time (press, release); held keys and key repeat
  cannot be expressed.
- The mouse is relative (like a touchpad); there is no absolute positioning,
  and it is available over the network only.
- There is no channel back from the host; the terminal page and the serial
  echo show what was sent, not what the host displays.
- A web page cannot capture shortcuts the browser or operating system
  reserves (for example Ctrl-W, Ctrl-T, Alt-Tab); use `/api/keys` for those.
- No authentication or TLS.
- Pico W, Pico 2 W: the access point address is fixed to 192.168.4.1/24 by
  the firmware, and there is no Ethernet support.
