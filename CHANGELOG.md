# Changelog

## 2.0.0

Breaking changes:

- License changed from GPL-3.0-only to GPL-2.0-or-later
- Package renamed: `pip install hero-ky040`, `from hero_ky040 import Encoder`
  (was distribution `KY040`, import `from HeRo.KY040 import Encoder`)
- Uses libgpiod v2 (`gpiod` >= 2.0) instead of RPi.GPIO. RPi.GPIO sets up edge detection
  through the deprecated sysfs GPIO interface, which fails on Raspberry Pi kernels 6.x.
- Default `gpioMode` is `"BCM"`

Changes:

- The kernel reports every edge; one event thread feeds the levels into the existing table
  based filters, no polling timers
- Filters start from the real idle levels of the pins
- Button debouncing by the kernel (`buttonDebounce`, default 5 ms)
- GPIO chip found by label (`pinctrl-bcm2835`), selectable with `chip`
- `close()` and context manager support to release the GPIO lines
- Project layout: `pyproject.toml` (hatchling), `src/` layout, type marker `py.typed`, tests
  with a fake libgpiod, example in `examples/`

## 1.2.0

- Selectable GPIO mode `"BOARD"` or `"BCM"`

## 1.1

- Info message on program start in the example

## 1.0

- First release: KY-040 with RPi.GPIO and software filtering
