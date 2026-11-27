import asyncio

from microdot.test_client import TestClient

from kbd.layouts import ALT, CTRL, SHIFT
from kbd.web import create


class Config:
    LAYOUT = "us"


def client(kbd, mouse=None):
    return TestClient(create(kbd, mouse, Config))


def run(coro):
    return asyncio.run(coro)


def test_index(kbd):
    res = run(client(kbd).get("/"))
    assert res.status_code == 200 and "text/html" in res.headers["Content-Type"]
    assert b"WebSocket" in res.body


def test_index_from_frozen_page(kbd, monkeypatch):
    from kbd import web

    monkeypatch.setattr(web, "PAGE", b"<!doctype html><title>frozen</title>")
    res = run(client(kbd).get("/"))
    assert res.status_code == 200 and "text/html" in res.headers["Content-Type"]
    assert res.body == b"<!doctype html><title>frozen</title>"


def test_status(kbd):
    kbd.leds = 2
    res = run(client(kbd).get("/api/status"))
    assert res.json == {
        "usb": True,
        "leds": {"num": False, "caps": True, "scroll": False},
        "layout": "us",
        "layouts": ["de", "us"],
        "mouse": False,
    }


def test_text(kbd):
    res = run(client(kbd).post("/api/text", body="Hi\n\x1b[A\x1b"))
    assert res.status_code == 200 and res.json == {"keys": 5, "dropped": 0}
    assert kbd.sent == [(SHIFT, 0x0B), (0, 0x0C), (0, 0x28), (0, 0x52), (0, 0x29)]


def test_text_large_body(kbd):
    res = run(client(kbd).post("/api/text", body="ab" * 50000))
    assert res.json == {"keys": 100000, "dropped": 0}
    assert kbd.sent[-2:] == [(0, 0x04), (0, 0x05)]


def test_text_layout_parameter(kbd):
    res = run(client(kbd).post("/api/text?layout=de", body="zä☃"))
    assert res.json == {"keys": 2, "dropped": 1}
    assert kbd.sent == [(0, 0x1C), (0, 0x34)]
    assert run(client(kbd).post("/api/text?layout=xx", body="a")).status_code == 400


def test_text_empty(kbd):
    assert run(client(kbd).post("/api/text")).json == {"keys": 0, "dropped": 0}


def test_keys(kbd):
    res = run(client(kbd).post("/api/keys", body="ctrl+alt+delete f5"))
    assert res.json == {"keys": 2}
    assert kbd.sent == [(CTRL | ALT, 0x4C), (0, 0x3E)]
    res = run(client(kbd).post("/api/keys", body="nosuchkey"))
    assert res.status_code == 400 and "nosuchkey" in res.json["error"]
    assert run(client(kbd).post("/api/keys?layout=xx", body="a")).status_code == 400


def test_not_connected(kbd, mouse, capsys):
    kbd.connected = mouse.connected = False
    c = client(kbd, mouse)
    for path in ("/api/text", "/api/keys", "/api/mouse"):
        res = run(c.post(path, body="a" if "mouse" not in path else "move 1 1"))
        assert res.status_code == 503 and res.json == {"error": "USB host not connected"}
    assert run(c.get("/api/status")).json["usb"] is False
    # An expected condition: nothing is logged to the console.
    out = capsys.readouterr()
    assert out.out == "" and out.err == ""


def test_websocket(kbd):
    replies = []

    def session():
        yield "ls\r"
        yield b"\x1b"  # a message is flushed: lone ESC is the Escape key
        yield "\x1b[1;5C"
        kbd.connected = False
        replies.append((yield "x"))  # resumed with the server's message
        kbd.connected = True
        yield "y"

    run(client(kbd).websocket("/ws", session))
    assert kbd.sent == [(0, 0x0F), (0, 0x16), (0, 0x28), (0, 0x29), (CTRL, 0x4F), (0, 0x1C)]
    assert replies == ['{"error": "USB host not connected"}']


def test_mouse_commands(kbd, mouse):
    res = run(client(kbd, mouse).post("/api/mouse", body="move 40 -10 click left scroll -3"))
    assert res.json == {"reports": 4}
    assert mouse.sent == [(0, 40, -10, 0), (1, 0, 0, 0), (0, 0, 0, 0), (0, 0, 0, -3)]
    assert run(client(kbd, mouse).get("/api/status")).json["mouse"] is True


def test_mouse_button_state_persists_between_requests(kbd, mouse):
    c = client(kbd, mouse)
    run(c.post("/api/mouse", body="press left"))
    run(c.post("/api/mouse", body="move 5 5 release left"))
    assert mouse.sent == [(1, 0, 0, 0), (1, 5, 5, 0), (0, 0, 0, 0)]


def test_mouse_errors(kbd, mouse):
    res = run(client(kbd, mouse).post("/api/mouse", body="move 1 1 jump"))
    assert res.status_code == 400 and "jump" in res.json["error"]
    assert mouse.sent == []  # nothing is sent from a body with an error
    mouse.connected = False
    assert run(client(kbd, mouse).post("/api/mouse", body="move 1 1")).status_code == 503


def test_mouse_disabled(kbd):
    assert run(client(kbd).post("/api/mouse", body="move 1 1")).status_code == 404
    assert run(client(kbd).get("/ws/mouse")).status_code == 404


def test_mouse_websocket(kbd, mouse):
    replies = []

    def session():
        yield bytes((0, 5, 0xFB, 0))  # move 5, -5
        yield bytes((1, 0, 0, 0, 1, 127, 0, 0xFF))  # two reports in one message
        yield "ignored"
        yield b"\x00\x01\x02"  # not a multiple of 4: ignored
        mouse.connected = False
        replies.append((yield bytes((1, 1, 1, 0))))
        mouse.connected = True
        yield bytes((0xFF, 0, 0, 1))  # only the three button bits are used

    run(client(kbd, mouse).websocket("/ws/mouse", session))
    assert mouse.sent == [
        (0, 5, -5, 0), (1, 0, 0, 0), (1, 127, 0, -1), (7, 0, 0, 1),
        (0, 0, 0, 0),  # buttons released when the connection ends
    ]
    assert replies == ['{"error": "USB host not connected"}']
