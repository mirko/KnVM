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

## Firmware images

A firmware image contains MicroPython, the application, its libraries and
the web page; nothing has to be copied to the board afterwards.

| File | Board | Flashing |
|---|---|---|
| `esp-hid-keyboard-ESP32_GENERIC_S3.bin` | ESP32-S3, no or quad-SPI PSRAM | `esptool --chip esp32s3 write-flash 0 FILE` |
| `esp-hid-keyboard-ESP32_GENERIC_S3-SPIRAM_OCT.bin` | ESP32-S3 with octal-SPI PSRAM (for example N16R8, N8R8) | `esptool --chip esp32s3 write-flash 0 FILE` |
| `esp-hid-keyboard-ESP32_GENERIC_S2.bin` | ESP32-S2 | `esptool --chip esp32s2 write-flash 0x1000 FILE` |
| `esp-hid-keyboard-RPI_PICO_W.uf2` | Raspberry Pi Pico W | copy to the drive the board shows with BOOTSEL held at power-up |
| `esp-hid-keyboard-RPI_PICO2_W.uf2` | Raspberry Pi Pico 2 W | as above |

On a board that held something else before, run `esptool erase-flash`
first.

### Settings of a flashed image

The image starts with the settings of `src/config.py` as they were at build
time, including the Wi-Fi name and password. A `config.py` on the board's
filesystem takes precedence over the built-in one:

    mpremote resume cp my-config.py :config.py

On ESP32 the console is the typing port by default, so the board has to be
at the MicroPython prompt first: open a terminal program on the bridge port,
reset the board, press Ctrl-C within two seconds, close the terminal
program, then run the command above and reset again.

### Building an image

    git submodule update --init
    git clone -b v1.29.0 https://github.com/micropython/micropython
    cd micropython
    make -C mpy-cross
    make -C ports/esp32 BOARD=ESP32_GENERIC_S3 submodules
    make -C ports/esp32 BOARD=ESP32_GENERIC_S3 FROZEN_MANIFEST=/path/to/esp-hid-keyboard/manifest.py

This needs the ESP-IDF version the MicroPython release names in
`ports/esp32/README.md` (for `ports/rp2`, the `arm-none-eabi` toolchain).
[manifest.py](../manifest.py) lists what goes into the image.

### Releases

[.github/workflows/firmware.yml](../.github/workflows/firmware.yml) runs the
tests on every push. For a tag starting with `v` it also builds all images
and publishes them as a GitHub release with checksums:

    git tag v0.1.0
    git push origin v0.1.0

A manual run of the workflow builds the images without a release; they are
then attached to the run as artifacts.
