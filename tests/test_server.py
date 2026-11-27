# The application on a real TCP socket, with a minimal HTTP/WebSocket client.

import asyncio
import base64
import os
import socket

from kbd.layouts import SHIFT
from kbd.web import create


class Config:
    LAYOUT = "us"


def serve(kbd, client):
    async def main():
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        app = create(kbd, None, Config)
        server = asyncio.create_task(app.start_server(host="127.0.0.1", port=port))
        for _ in range(100):
            try:
                reader, writer = await asyncio.open_connection("127.0.0.1", port)
                break
            except OSError:
                await asyncio.sleep(0.01)
        try:
            return await asyncio.wait_for(client(reader, writer), 5)
        finally:
            writer.close()
            app.shutdown()
            await server

    return asyncio.run(main())


def frame(payload, opcode=1):
    assert len(payload) < 126
    mask = os.urandom(4)
    body = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
    return bytes((0x80 | opcode, 0x80 | len(payload))) + mask + body


async def upgrade(reader, writer, path):
    key = base64.b64encode(os.urandom(16)).decode()
    writer.write(
        (
            "GET %s HTTP/1.1\r\nHost: x\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
            "Sec-WebSocket-Version: 13\r\nSec-WebSocket-Key: %s\r\n\r\n" % (path, key)
        ).encode()
    )
    head = await reader.readuntil(b"\r\n\r\n")
    assert head.startswith(b"HTTP/1.1 101")


async def message(reader):
    head = await reader.readexactly(2)
    return head[0] & 0x0F, await reader.readexactly(head[1])


def test_post_text_sent_in_pieces(kbd):
    async def client(reader, writer):
        writer.write(b"POST /api/text HTTP/1.1\r\nHost: x\r\nContent-Length: 6\r\n\r\nAb")
        await writer.drain()
        await asyncio.sleep(0.05)
        writer.write(b"\x1b[")
        await writer.drain()
        await asyncio.sleep(0.05)
        writer.write(b"A\r")
        return await reader.read()

    response = serve(kbd, client)
    assert response.startswith(b"HTTP/1.0 200") and response.endswith(b'{"keys": 4, "dropped": 0}')
    assert kbd.sent == [(SHIFT, 0x04), (0, 0x05), (0, 0x52), (0, 0x28)]


def test_websocket(kbd):
    async def client(reader, writer):
        await upgrade(reader, writer, "/ws?layout=de")
        writer.write(frame("zö".encode()) + frame(b"\x1b", opcode=2))
        await writer.drain()
        for _ in range(100):
            if len(kbd.sent) == 3:
                break
            await asyncio.sleep(0.01)

    serve(kbd, client)
    assert kbd.sent == [(0, 0x1C), (0, 0x33), (0, 0x29)]


def test_websocket_unknown_layout(kbd):
    async def client(reader, writer):
        await upgrade(reader, writer, "/ws?layout=xx")
        return await message(reader)

    assert serve(kbd, client) == (1, b'{"error": "unknown layout"}')
