# HTTP API

The server listens on all interfaces, port `HTTP_PORT` (default 80). There is
no authentication; access control is the network itself (WPA2 on the access
point).

Common to all typing endpoints:

- Query parameter `layout` (`us`, `de`) selects the layout of the host for
  this request or connection. Default: `LAYOUT` from `config.py`.
- Keys from concurrent requests are not interleaved within one request body
  or WebSocket message.
- A request returns after its keys have been sent to the host. The typing
  rate is 500 / `USB_POLL_MS` keys per second (62 with the default).
- `503 {"error": "USB host not connected"}` if the host does not fetch key
  reports (unplugged, not enumerated, suspended). Keys sent before the error
  are not undone.

## `POST /api/text`

Types the request body. The body is the same byte stream a terminal sends
(see [Input stream](#input-stream)); plain UTF-8 text is the common case.
`Content-Length` is required, at most 1 MiB. The body is consumed while
typing, so memory use is independent of its size.

    curl --data-binary 'echo hello' http://192.168.4.1/api/text
    curl --data-binary @script.sh 'http://192.168.4.1/api/text?layout=de'

Response: `{"keys": <key presses sent>, "dropped": <characters without a key
in the layout>}`. `400` for an unknown layout.

## `POST /api/keys`

Presses key combinations that a character stream cannot express. The body
(at most 1024 bytes) is a whitespace-separated list of chords; each chord is
pressed and released in order. A chord is `+`-joined modifiers and at most
one key:

| Element | Values |
|---|---|
| Modifiers | `ctrl` `shift` `alt` `altgr` `gui` |
| Named keys | `enter` `esc` `backspace` `tab` `space` `insert` `delete` `home` `end` `pageup` `pagedown` `up` `down` `left` `right` `f1`…`f12` `capslock` `numlock` `scrolllock` `printscreen` `pause` `menu` |
| Character | any character of the layout; its Shift/AltGr is added (`ctrl+C` is Ctrl+Shift+C) |
| Raw | HID keyboard usage `0x01`…`0x65` |

Names are case-insensitive. A chord of modifiers only is valid (`gui`).

    curl -d 'ctrl+alt+delete' http://192.168.4.1/api/keys
    curl -d 'gui+r' http://192.168.4.1/api/keys

Response: `{"keys": <chords sent>}`. `400 {"error": ...}` for an unknown key
or layout; nothing is sent in that case.

## `GET /api/status`

    {"usb": true,
     "leds": {"num": false, "caps": false, "scroll": false},
     "layout": "us",
     "layouts": ["de", "us"],
     "mouse": true}

`usb`: the host has configured the device. `leds`: lock state as last
reported by the host. `layout`: configured default. `mouse`: the device has
the mouse interface (`USB_MOUSE`).

## `GET /ws` (WebSocket)

Each message (text or binary, at most 8 KiB) is an [input stream](#input-stream)
fragment and is typed on receipt. A message must contain complete escape
sequences: an `ESC` at the end of a message is the Escape key.

The server sends a text message `{"error": "..."}` when keys could not be
sent; it sends nothing on success. An unknown `layout` is reported that way,
followed by the close of the connection.

## `POST /api/mouse`

Only with `USB_MOUSE`; `404` otherwise. The body (at most 1024 bytes) is a
whitespace-separated sequence of commands, executed in order:

| Command | Effect |
|---|---|
| `move DX DY` | relative movement; positive is right and down |
| `scroll N` | wheel; positive is up (away from the user) |
| `click BUTTON` | press and release |
| `press BUTTON`, `release BUTTON` | hold and release, for dragging |

`BUTTON` is `left`, `right` or `middle`. Numbers are integers from -10000 to
10000; movement beyond the 8-bit range of a report is split into several
reports. The unit is that of a mouse: the host applies its pointer speed and
acceleration.

    curl -d 'move 200 0 click left' http://192.168.4.1/api/mouse
    curl -d 'press left move 0 150 release left' http://192.168.4.1/api/mouse

A button pressed by `press` stays held after the request, until released.

Response: `{"reports": <mouse reports sent>}`. `400 {"error": ...}` for a
malformed body; nothing is sent in that case.

## `GET /ws/mouse` (WebSocket)

Only with `USB_MOUSE`. Each binary message consists of one or more mouse
reports of 4 bytes:

| Byte | Content |
|---|---|
| 0 | buttons held: bit 0 left, bit 1 right, bit 2 middle |
| 1 | X movement, signed |
| 2 | Y movement, signed |
| 3 | wheel, signed |

The button byte is the complete state, not a change. Other messages are
ignored. Reports are sent to the host at the USB polling rate
(1000 / `USB_POLL_MS` per second); a client should combine movement and send
fewer messages than that. When the connection ends, held buttons are
released.

The server sends `{"error": "..."}` as for `/ws`.

## `GET /`

Terminal page; its live mode uses `/ws`, its line mode `POST /api/text`, its
mouse mode `/ws/mouse`.

## Input stream

Used by the serial port, `/api/text` and `/ws`.

| Input | Key |
|---|---|
| Printable characters (UTF-8) | key and modifiers from the layout; characters without a key are dropped |
| `CR`, `LF`, `CR LF` | Enter |
| `HT` | Tab |
| `BS`, `DEL` | Backspace |
| `NUL` | Ctrl+Space |
| `0x01`…`0x1A` (other than the above) | Ctrl+A … Ctrl+Z (the key carrying the letter in the layout) |
| `0x1C`…`0x1F` | Ctrl + the key of `\` `]` `^` `_` |
| `ESC` alone | Escape |
| `ESC` + any of the above | Alt + that key |
| `ESC [ A/B/C/D/H/F`, `ESC O A/B/C/D/H/F` | Up, Down, Right, Left, Home, End |
| `ESC O P/Q/R/S` | F1 … F4 |
| `ESC [ n ~` | 1, 7 Home; 2 Insert; 3 Delete; 4, 8 End; 5 Page Up; 6 Page Down; 11–15 F1–F5; 17–21 F6–F10; 23, 24 F11, F12 |
| `ESC [ 1 ; m X`, `ESC [ n ; m ~` | as above with modifiers, `m` = 1 + (1 Shift, 2 Alt, 4 Ctrl, 8 GUI) |
| `ESC [ Z` | Shift+Tab |

Other escape sequences are ignored. `ESC [` and `ESC O` always start a
sequence, so Alt+[ and Alt+Shift+O cannot be expressed in the stream; use
`/api/keys`.

On the serial port an `ESC` not followed by another byte within 50 ms is the
Escape key.

Dead keys of a layout (`de`: `^` `´` `` ` ``) are typed as the key followed
by Space, which yields the character on hosts with the standard layout
variant.
