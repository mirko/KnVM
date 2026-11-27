import asyncio
import os
import sys

import pytest

SRC = os.path.join(os.path.dirname(__file__), "..", "src")
sys.path.insert(0, SRC)
# src/ is copied to the device as it is: leave no __pycache__ in it.
sys.dont_write_bytecode = True

from kbd import NotConnected  # noqa: E402


class FakeKeyboard:
    def __init__(self):
        self.lock = asyncio.Lock()
        self.connected = True
        self.leds = 0
        self.sent = []

    async def send(self, events):
        n = 0
        for event in events:
            if not self.connected:
                raise NotConnected
            self.sent.append(event)
            n += 1
        return n


class FakeMouse:
    def __init__(self):
        self.lock = asyncio.Lock()
        self.connected = True
        self.buttons = 0
        self.sent = []

    async def send(self, buttons, dx=0, dy=0, wheel=0):
        if not self.connected:
            raise NotConnected
        self.sent.append((buttons, dx, dy, wheel))
        self.buttons = buttons
        return 1


@pytest.fixture
def kbd():
    return FakeKeyboard()


@pytest.fixture
def mouse():
    return FakeMouse()


@pytest.fixture(autouse=True)
def in_src(monkeypatch):
    monkeypatch.chdir(SRC)  # the device serves www/ relative to its root
