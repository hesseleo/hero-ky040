# hero-ky040

Python driver for the KY-040 rotary encoder on Linux, e.g. a Raspberry Pi.

<img src="https://sensorkit.joy-it.net/files/files/sensors/KY-040/KY-040.png" alt="KY-040 rotary encoder module" width="260">

<sub>Picture: [Joy-IT SensorKit, KY-040](https://sensorkit.joy-it.net/en/sensors/ky-040)</sub>

- Uses the Linux GPIO character device (libgpiod v2): the kernel reports every edge, no polling
- Software filtering of the noisy encoder signals, no hardware changes needed
- One or more encoders, on any GPIO pins
- Callbacks for rotation (clockwise / counterclockwise) and button (pressed / released)

The filter is based on the work of John Main, who explains very well how to tame the noisy
KY-040: https://www.best-microcontroller-projects.com/rotary-encoder.html

## Requirements

- Linux with the GPIO character device (`/dev/gpiochip*`), e.g. Raspberry Pi kernels 6.x, where
  the old sysfs based edge detection of RPi.GPIO no longer works
- Python >= 3.9 with the libgpiod v2 bindings (`gpiod` >= 2.0). They are installed with the
  package; on Debian / Raspberry Pi OS >= trixie also as `python3-libgpiod`
  (bookworm only has v1.6)
- Read and write access to `/dev/gpiochip*` (root or group `gpio`)

## Installation

```sh
pip install git+https://github.com/hesseleo/hero-ky040.git
```

## Wiring

| KY-040 | Raspberry Pi |
|---|---|
| CLK | any GPIO, e.g. GPIO5 (pin 29) |
| DT | any GPIO, e.g. GPIO6 (pin 31) |
| SW | any GPIO, e.g. GPIO13 (pin 33) |
| + | 3.3 V |
| GND | GND |

The driver enables the internal pull-up resistors.

## Usage

```python
from hero_ky040 import Encoder

def onRotation(clockwise: bool) -> None:
    print("clockwise" if clockwise else "counterclockwise")

def onButton(pressed: bool) -> None:
    print("pressed" if pressed else "released")

encoder = Encoder(5, 6, 13, onRotation, onButton)            # BCM GPIO numbers
# or header pin numbers:
# encoder = Encoder(29, 31, 33, onRotation, onButton, "BOARD")
...
encoder.close()                                              # release the GPIO lines
```

The encoder is also a context manager (`with Encoder(...) as encoder:`). The callbacks run in the
event thread of the encoder, so they should return quickly.

`Encoder` parameters:

| Parameter | Default | Meaning |
|---|---|---|
| `clockPin`, `dataPin`, `buttonPin` | | pins connected to CLK, DT and SW |
| `rotaryCallback(clockwise)` | | called on every valid rotation step |
| `buttonCallback(pressed)` | | called on every valid button press and release |
| `gpioMode` | `"BCM"` | `"BCM"` (GPIO numbers) or `"BOARD"` (header pin numbers) |
| `chip` | GPIO chip labeled `pinctrl-bcm2835` | GPIO chip device, e.g. `/dev/gpiochip0` |
| `buttonDebounce` | 5 ms | debounce period of the button, applied by the kernel |

A complete example is in [examples/basic.py](examples/basic.py).

## Development

```sh
python3 -m venv .venv && . .venv/bin/activate
pip install pytest
python3 -m pytest                  # no hardware needed, libgpiod is faked
```

Changes per version: [CHANGELOG.md](CHANGELOG.md)

## Licence and Copyright

Copyright (c) 2022 HeRo Developers
Author: Leonhard Hesse

This program is free software; you can redistribute it and/or modify it under the terms of the
GNU General Public License as published by the Free Software Foundation; either version 2 of the
License, or (at your option) any later version.

This program is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; without
even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU
General Public License for more details.

You should have received a copy of the GNU General Public License along with this program; if
not, see <https://www.gnu.org/licenses/>.
