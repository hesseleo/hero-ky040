"""A fake libgpiod v2 (python3-gpiod), so the encoder runs without GPIO hardware.

The fake request keeps the current pin levels. A test changes a level with
FakeRequest.set(pin, high), which queues an edge event like the kernel does;
the event thread of the Encoder reads it and runs the filters.
"""

import enum
import sys
import threading
import types
from collections import deque
from datetime import timedelta

import pytest


class Type(enum.Enum):
    RISING_EDGE = 1
    FALLING_EDGE = 2


class EdgeEvent:
    Type = Type

    def __init__(self, offset, eventType):
        self.line_offset = offset
        self.event_type = eventType


class Value(enum.Enum):
    INACTIVE = 0
    ACTIVE = 1


Direction = enum.Enum("Direction", "INPUT OUTPUT")
Bias = enum.Enum("Bias", "PULL_UP PULL_DOWN DISABLED")
Edge = enum.Enum("Edge", "NONE RISING FALLING BOTH")


class LineSettings:
    def __init__(self, **kwargs):
        self.__dict__.update(kwargs)


class FakeRequest:
    def __init__(self, path, consumer, config):
        self.path = path
        self.consumer = consumer
        self.config = config
        self.levels = {}
        for pins in config:
            for pin in (pins if isinstance(pins, tuple) else (pins,)):
                self.levels[pin] = True             # pull-up: idle high
        self.released = False
        self._events = deque()
        self._condition = threading.Condition()
        self._waiting = False                       # encoder thread waits for events

    # --- libgpiod API used by the encoder
    def get_values(self, pins):
        return [Value.ACTIVE if self.levels[p] else Value.INACTIVE for p in pins]

    def wait_edge_events(self, timeout):
        with self._condition:
            # back here: the callbacks of the previous events have run
            self._waiting = True
            self._condition.notify_all()
            try:
                return self._condition.wait_for(lambda: self._events, timeout.total_seconds())
            finally:
                self._waiting = False

    def read_edge_events(self):
        with self._condition:
            events = list(self._events)
            self._events.clear()
            return events

    def release(self):
        self.released = True

    # --- test helpers
    def set(self, pin, high):
        """Change a pin level; queues an edge event if the level changes."""
        with self._condition:
            if self.levels[pin] == high:
                return
            self.levels[pin] = high
            self._events.append(EdgeEvent(pin, Type.RISING_EDGE if high else Type.FALLING_EDGE))
            self._condition.notify_all()

    def drain(self, timeout=2.0):
        """Wait until the encoder thread has processed all events (callbacks included)."""
        with self._condition:
            assert self._condition.wait_for(lambda: self._waiting and not self._events, timeout), \
                "encoder thread did not process the events"


class FakeGpiod:
    """Collects the requests so the tests can reach them."""

    def __init__(self):
        self.requests = []

    def request_lines(self, path, consumer, config):
        request = FakeRequest(path, consumer, config)
        self.requests.append(request)
        return request


@pytest.fixture
def gpiod(monkeypatch):
    fake = FakeGpiod()

    gpiodModule = types.ModuleType("gpiod")
    gpiodModule.LineSettings = LineSettings
    gpiodModule.request_lines = fake.request_lines
    gpiodModule.is_gpiochip_device = lambda path: True
    gpiodModule.Chip = None                         # tests pass chip= explicitly
    edgeEventModule = types.ModuleType("gpiod.edge_event")
    edgeEventModule.EdgeEvent = EdgeEvent
    lineModule = types.ModuleType("gpiod.line")
    lineModule.Bias, lineModule.Direction, lineModule.Edge, lineModule.Value = Bias, Direction, Edge, Value

    monkeypatch.setitem(sys.modules, "gpiod", gpiodModule)
    monkeypatch.setitem(sys.modules, "gpiod.edge_event", edgeEventModule)
    monkeypatch.setitem(sys.modules, "gpiod.line", lineModule)
    for name in [m for m in sys.modules if m == "hero_ky040" or m.startswith("hero_ky040.")]:
        monkeypatch.delitem(sys.modules, name)

    # close() waits for the event thread, which wakes up every WAIT_TIMEOUT
    from hero_ky040 import Encoder
    monkeypatch.setattr(Encoder, "WAIT_TIMEOUT", timedelta(milliseconds=10))
    return fake
