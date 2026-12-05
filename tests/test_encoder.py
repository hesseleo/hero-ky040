"""Encoder filters and GPIO setup, run against the fake gpiod from conftest.py."""

import pytest

CLK, DT, SW = 5, 6, 13                                  # BCM


@pytest.fixture
def encoder(gpiod):
    from hero_ky040 import Encoder

    events = []
    enc = Encoder(CLK, DT, SW, lambda cw: events.append("cw" if cw else "ccw"),
                  lambda pressed: events.append("press" if pressed else "release"),
                  chip="/dev/gpiochip0")
    request = gpiod.requests[-1]
    yield enc, request, events
    enc.close()


def turn(request, steps):
    """steps: list of (pin, high) level changes."""
    for pin, high in steps:
        request.set(pin, high)
    request.drain()


# one detent from rest (CLK and DT high), as (pin, level)
CLOCKWISE = [(CLK, False), (DT, False), (CLK, True), (DT, True)]
COUNTERCLOCKWISE = [(DT, False), (CLK, False), (DT, True), (CLK, True)]


def test_clockwise(encoder):
    enc, request, events = encoder
    turn(request, CLOCKWISE)
    assert events == ["cw"]


def test_counterclockwise(encoder):
    enc, request, events = encoder
    turn(request, COUNTERCLOCKWISE)
    assert events == ["ccw"]


def test_several_detents(encoder):
    enc, request, events = encoder
    turn(request, CLOCKWISE * 3 + COUNTERCLOCKWISE * 2)
    assert events == ["cw", "cw", "cw", "ccw", "ccw"]


def test_contact_bounce_is_filtered(encoder):
    enc, request, events = encoder
    bouncing = [(CLK, False), (CLK, True), (CLK, False),           # CLK bounces
                (DT, False), (DT, True), (DT, False),              # DT bounces
                (CLK, True), (DT, True)]
    turn(request, bouncing)
    assert events == ["cw"]


def test_button_press_and_release(encoder):
    enc, request, events = encoder
    turn(request, [(SW, False)])
    turn(request, [(SW, True)])
    assert events == ["press", "release"]


def test_button_does_not_disturb_rotation(encoder):
    enc, request, events = encoder
    turn(request, [(CLK, False), (DT, False), (SW, False), (CLK, True), (DT, True), (SW, True)])
    assert events == ["press", "cw", "release"]


def test_gpio_request(encoder):
    enc, request, events = encoder
    assert request.path == "/dev/gpiochip0"
    assert request.consumer == "HeRo-KY040"
    rotary, button = request.config.values()
    assert list(request.config) == [(CLK, DT), SW]
    assert rotary.edge_detection.name == "BOTH" and rotary.bias.name == "PULL_UP"
    assert button.debounce_period.total_seconds() == pytest.approx(0.005)


def test_board_pin_numbers(gpiod):
    from hero_ky040 import Encoder

    with Encoder(29, 31, 33, print, print, "BOARD", chip="/dev/gpiochip0"):
        pass
    assert list(gpiod.requests[-1].config) == [(5, 6), 13]


def test_invalid_gpio_mode(gpiod):
    from hero_ky040 import Encoder

    with pytest.raises(ValueError):
        Encoder(CLK, DT, SW, print, print, "WIRING")


def test_close_releases_the_lines(gpiod):
    from hero_ky040 import Encoder

    enc = Encoder(CLK, DT, SW, print, print, chip="/dev/gpiochip0")
    enc.close()
    assert gpiod.requests[-1].released


def test_version(gpiod):
    import hero_ky040

    assert hero_ky040.__version__ == "2.0.0"
