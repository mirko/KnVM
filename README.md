# KnVM - Keyboard-noVideo-Mouse via USB-HID

## Disclaimer: Huge chunks of code LLM-generated

A small board that plugs into a computer as a USB keyboard and mouse and is
operated from somewhere else: a serial terminal, a web page (also on a
phone) or an HTTP API. MicroPython application for ESP32-S2/S3 boards and
the Raspberry Pi Pico W.

<p align="center">
  <img src="docs/images/board.jpg" width="380"
       alt="ESP32-S3 development board with two USB-C ports">
</p>

Example hardware: an ESP32-S3 development board (N16R8) with two USB-C ports.
The USB port towards the USB-UART bridge is the console, every input translated into an USB-HID keystroke.
The other USB port (`USB` or `OTG`) goes to the computer to be controlled.

| Live keyboard | Mouse |
|:---:|:---:|
| <img src="docs/images/live.png" width="270" alt="Live keyboard mode on a phone"> | <img src="docs/images/mouse.png" width="270" alt="Mouse mode on a phone"> |

The page served by the device, on a phone. In live mode keys are sent as
they are typed; the mouse mode is a touchpad with three buttons.

## Features

- Types what arrives on a serial port (minicom, screen, picocom, ...),
  including control, cursor and function keys.
- Web page with three modes: live typing, a line at a time with recall of
  earlier lines, and a touchpad mouse.
- HTTP API and WebSocket for scripts: text, key combinations such as
  `ctrl+alt+delete`, mouse movement, buttons and wheel. See
  [docs/API.md](docs/API.md).
- Own Wi-Fi access point with static credentials and ip settings.
- Keyboard layouts `us` and `de`.

## Hardware

| Board | Typing UART (3.3 V) | Network |
|---|---|---|
| ESP32-S2, ESP32-S3 | UART0: the board's USB-UART bridge port | Wi-Fi access point, optional Ethernet |
| Raspberry Pi Pico W, Pico 2 W | UART0: TX GP0, RX GP1 | Wi-Fi access point |

MicroPython 1.25 or later is required. Development and testing took place
on an ESP32-S3 (N16R8) with MicroPython 1.29.0.

## Easiest to flash a pre-built firmware file. Mind, when flashing and running the pre-compiled firmware image, that it creates an WiFi-AP with default credentials on startup.

The images are attached to the
[releases](../../releases); for an ESP32-S3:

    esptool --chip esp32s3 write-flash 0 esp-hid-keyboard-ESP32_GENERIC_S3-SPIRAM_OCT.bin

Which file fits which board, the other boards' commands and how to change
the settings of a flashed image: [docs/NOTES.md](docs/NOTES.md#firmware-images).

## Manual installation on already MicroPython (>=1.25) running SoC/board:

    mpremote mip install usb-device-keyboard

    # microdot: base server and WebSocket extension
    pip download --no-deps -d /tmp/microdot 'microdot==2.*'
    unzip /tmp/microdot/microdot-*.whl 'microdot/__init__.py' \
        'microdot/microdot.py' 'microdot/websocket.py' 'microdot/helpers.py' -d /tmp/microdot
    mpremote mkdir :lib/microdot
    mpremote cp /tmp/microdot/microdot/*.py :lib/microdot/

    # this application (edit src/config.py first)
    mpremote cp -r src/kbd src/www :
    mpremote cp src/config.py src/main.py :

After a reset the keyboard and mouse enumerate and the application starts.

## Use

Connect the board's native USB port to the computer to be controlled. Then
either

- join the Wi-Fi network `KnVM`
   - open `http://192.168.4.1/` in a web-browser,
   - use the API:
      curl --data-binary 'echo hello' http://192.168.4.1/api/text
      curl -d 'ctrl+alt+delete' http://192.168.4.1/api/keys
      curl -d 'move 200 0 click left' http://192.168.4.1/api/mouse
- connect to the UART (115200 8N1) e.g. via the board's second USB port and type in a terminal program,

## Configuration

All settings are constants in [src/config.py](src/config.py); nothing is
stored at run time. The ones to look at first:

- `LAYOUT`: must match the keyboard layout configured on the controlled computer, since USB keyboards send key positions, not characters.
- `AP_SSID`, `AP_PASSWORD`: the access point. Set an own password.
- `UART`: the typing port and its pins.
- `USB_MOUSE`, `USB_CDC`: for computers that accept a plain keyboard only.

## Good to know

- There is no authentication and no TLS: whoever can reach the device can type on the computer. The (by default static) WiFi-password is the only protection.
- The typing rate is about 62 keys per second by default.

More in [docs/NOTES.md](docs/NOTES.md): access to the MicroPython prompt, limits, differences between the boards.

## Tests

    pip install pytest microdot
    pytest tests                            # translation, mouse commands, HTTP, WebSocket
    micropython tests/run_micropython.py    # pure modules under MicroPython

## Credits

Board photo: ["ESP32-S3 on paper"](https://commons.wikimedia.org/wiki/File:ESP32-S3_on_paper.jpg)
by VectorVoyager, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0),
via Wikimedia Commons; resized.
