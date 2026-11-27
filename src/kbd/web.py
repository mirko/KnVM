# HTTP API and WebSocket; see docs/API.md.

import struct

from microdot import Microdot, Request, send_file
from microdot.websocket import WebSocket, with_websocket

from . import NotConnected
from .layouts import LAYOUTS
from .pointer import parse_mouse
from .term import Terminal, parse_chords

try:
    from .page import PAGE  # firmware builds: the page as a frozen module
except ImportError:
    PAGE = None  # the page is the file www/index.html

# Bodies are read from the socket in pieces while typing, never as a whole.
Request.max_body_length = 0
Request.max_content_length = 1024 * 1024
WebSocket.max_message_length = 8 * 1024


def create(kbd, mouse, cfg):
    # mouse: None if the device has no mouse interface.
    app = Microdot()

    def layout_of(request):
        return request.args.get("layout", cfg.LAYOUT)

    async def read_body(request):
        # Small command bodies; anything beyond 1024 bytes is ignored.
        body = b""
        while len(body) < min(request.content_length, 1024):
            data = await request.stream.read(1024 - len(body))
            if not data:
                break
            body += data
        return body

    def needs_host(handler):
        # NotConnected is an expected condition: answer 503 without passing
        # the exception to the server, which would log a traceback.
        async def wrapper(request):
            try:
                return await handler(request)
            except NotConnected:
                return {"error": "USB host not connected"}, 503

        return wrapper

    @app.get("/")
    async def index(request):
        if PAGE is None:
            return send_file("www/index.html")
        return PAGE, 200, {"Content-Type": "text/html; charset=UTF-8"}

    @app.get("/api/status")
    async def status(request):
        leds = kbd.leds
        return {
            "usb": kbd.connected,
            "leds": {"num": bool(leds & 1), "caps": bool(leds & 2), "scroll": bool(leds & 4)},
            "layout": cfg.LAYOUT,
            "layouts": sorted(LAYOUTS),
            "mouse": mouse is not None,
        }

    @app.post("/api/text")
    @needs_host
    async def text(request):
        try:
            term = Terminal(layout_of(request))
        except KeyError:
            return {"error": "unknown layout"}, 400
        keys = 0
        left = request.content_length
        async with kbd.lock:
            while left > 0:
                data = await request.stream.read(min(left, 512))
                if not data:
                    break
                left -= len(data)
                keys += await kbd.send(term.feed(data))
            keys += await kbd.send(term.flush())
        return {"keys": keys, "dropped": term.dropped}

    @app.post("/api/keys")
    @needs_host
    async def keys(request):
        body = await read_body(request)
        try:
            events = parse_chords(body.decode(), layout_of(request))
        except KeyError:
            return {"error": "unknown layout"}, 400
        except ValueError as e:
            return {"error": str(e)}, 400
        async with kbd.lock:
            return {"keys": await kbd.send(events)}

    @app.get("/ws")
    @with_websocket
    async def ws(request, ws):
        try:
            term = Terminal(layout_of(request))
        except KeyError:
            await ws.send('{"error": "unknown layout"}')
            return
        while True:
            data = await ws.receive()
            if isinstance(data, str):
                data = data.encode()
            try:
                async with kbd.lock:
                    await kbd.send(term.feed(data))
                    await kbd.send(term.flush())
            except NotConnected:
                term.flush()
                await ws.send('{"error": "USB host not connected"}')

    if mouse is None:
        return app

    @app.post("/api/mouse")
    @needs_host
    async def mouse_commands(request):
        body = await read_body(request)
        async with mouse.lock:
            try:
                steps = parse_mouse(body.decode(), mouse.buttons)
            except ValueError as e:
                return {"error": str(e)}, 400
            reports = 0
            for step in steps:
                reports += await mouse.send(*step)
        return {"reports": reports}

    @app.get("/ws/mouse")
    @with_websocket
    async def ws_mouse(request, ws):
        try:
            while True:
                data = await ws.receive()
                if isinstance(data, str) or len(data) % 4:
                    continue
                try:
                    async with mouse.lock:
                        for i in range(0, len(data), 4):
                            buttons, dx, dy, wheel = struct.unpack_from("Bbbb", data, i)
                            await mouse.send(buttons & 7, dx, dy, wheel)
                except NotConnected:
                    await ws.send('{"error": "USB host not connected"}')
        finally:
            # A client that disappears must not leave a button held.
            if mouse.buttons:
                try:
                    async with mouse.lock:
                        await mouse.send(0)
                except NotConnected:
                    pass

    return app
