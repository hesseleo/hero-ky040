# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (c) 2022 HeRo Developers
# Author: Leonhard Hesse
# Created: September 2022

# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.

# This program is distributed in the hope that it will be useful, but
# WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU
# General Public License for more details.

# You should have received a copy of the GNU General Public License
# along with this program; if not, see <https://www.gnu.org/licenses/>.

import glob
import threading
from datetime import timedelta

import gpiod
from gpiod.edge_event import EdgeEvent
from gpiod.line import Bias, Direction, Edge, Value

# Raspberry Pi 40-pin header: BOARD pin number -> BCM GPIO number
BOARD_TO_BCM = {
    3: 2, 5: 3, 7: 4, 8: 14, 10: 15, 11: 17, 12: 18, 13: 27, 15: 22, 16: 23,
    18: 24, 19: 10, 21: 9, 22: 25, 23: 11, 24: 8, 26: 7, 27: 0, 28: 1, 29: 5,
    31: 6, 32: 12, 33: 13, 35: 19, 36: 16, 37: 26, 38: 20, 40: 21,
}

# label of the SoC GPIO controller on all Raspberry Pi models up to the Pi 4
DEFAULT_CHIP_LABEL = "pinctrl-bcm2835"


def findGpioChip(label: str = DEFAULT_CHIP_LABEL) -> str:
    """Return the path of the GPIO chip with the given label (e.g. /dev/gpiochip0)."""
    for path in sorted(glob.glob("/dev/gpiochip*")):
        if not gpiod.is_gpiochip_device(path):
            continue
        with gpiod.Chip(path) as chip:
            if chip.get_info().label == label:
                return path
    raise RuntimeError("KY040: no GPIO chip with label '%s' found" % label)


class Encoder:
    """A class that represents an encoder of type KY-040.

    On object creation pass the pins connected to CLK, DT and SW as well as two callback functions
    to call when a rotation of the encoder or a state change of the button occurs.

    The pins are read via the Linux GPIO character device (libgpiod v2). The kernel reports every
    edge on CLK, DT and SW, a single background thread waits for these events and feeds the new
    pin levels into a table based filter that removes the bouncing of the KY-040
    (see https://www.best-microcontroller-projects.com/rotary-encoder.html).
    No polling is needed, so the CPU is idle while nobody touches the encoder.
    """

    ROT_ENC_TABLE = [0,1,1,0,1,0,0,1,1,0,0,1,0,1,1,0]
    BUT_ENC_TABLE = [0,1,1,0]

    CONSUMER = "HeRo-KY040"
    WAIT_TIMEOUT = timedelta(milliseconds=500)

    def __init__(self, clockPin: int, dataPin: int, buttonPin: int, rotaryCallback, buttonCallback,
                 gpioMode: str = "BCM", chip: str = None,
                 buttonDebounce: timedelta = timedelta(milliseconds=5)):
        """
        clockPin, dataPin, buttonPin: pins connected to CLK, DT and SW
        rotaryCallback(clockwise: bool): called on a valid rotation step
        buttonCallback(pressed: bool):   called on a valid button press / release
        gpioMode:  "BCM" (GPIO numbers) or "BOARD" (header pin numbers)
        chip:      GPIO chip device, default: the chip labeled pinctrl-bcm2835
        buttonDebounce: debounce period for the button, applied by the kernel
        """
        if gpioMode == "BOARD":
            clockPin, dataPin, buttonPin = (BOARD_TO_BCM[p] for p in (clockPin, dataPin, buttonPin))
        elif gpioMode != "BCM":
            raise ValueError("KY040: gpioMode must be 'BCM' or 'BOARD'")

        self.clockPin = clockPin
        self.dataPin = dataPin
        self.buttonPin = buttonPin
        self.rotaryCallback = rotaryCallback
        self.buttonCallback = buttonCallback

        # initialize filter and storage variables
        self.prevNextCodeRot = 0
        self.storageRot = 0
        self.prevNextCodeBut = 0
        self.storageBut = 0

        rotarySettings = gpiod.LineSettings(
            direction=Direction.INPUT, bias=Bias.PULL_UP, edge_detection=Edge.BOTH)
        buttonSettings = gpiod.LineSettings(
            direction=Direction.INPUT, bias=Bias.PULL_UP, edge_detection=Edge.BOTH,
            debounce_period=buttonDebounce)

        self.__request = gpiod.request_lines(
            chip or findGpioChip(),
            consumer=self.CONSUMER,
            config={
                (self.clockPin, self.dataPin): rotarySettings,
                self.buttonPin: buttonSettings,
            },
        )

        # current pin levels (True = high), updated from the edge events
        self.__levels = {
            pin: value == Value.ACTIVE
            for pin, value in zip((self.clockPin, self.dataPin, self.buttonPin),
                                  self.__request.get_values([self.clockPin, self.dataPin, self.buttonPin]))
        }

        # start the filters from the real idle state instead of "all pins low"
        # rotation: last state = current DT/CLK levels
        self.prevNextCodeRot = (0x02 if self.__levels[self.dataPin] else 0) | \
                               (0x01 if self.__levels[self.clockPin] else 0)
        # button: idle high counts as a completed release (low -> high), so the
        # first press (high -> low) is reported right away
        if self.__levels[self.buttonPin]:
            self.prevNextCodeBut = 0x1
            self.storageBut = 0x1

        self.__stop = threading.Event()
        self.__thread = threading.Thread(target=self.__eventLoop, name="KY040", daemon=True)
        self.__thread.start()

    def close(self) -> None:
        """Stop the event thread and release the GPIO lines."""
        self.__stop.set()
        if self.__thread.is_alive() and self.__thread is not threading.current_thread():
            self.__thread.join()
        self.__request.release()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def __eventLoop(self) -> None:
        while not self.__stop.is_set():
            if not self.__request.wait_edge_events(self.WAIT_TIMEOUT):
                continue
            for event in self.__request.read_edge_events():
                pin = event.line_offset
                self.__levels[pin] = event.event_type == EdgeEvent.Type.RISING_EDGE
                if pin == self.buttonPin:
                    self.__readButton()
                else:
                    self.__readRotation()

    # filtering and validation of the rotation
    def __readRotation(self) -> None:

        self.prevNextCodeRot = self.prevNextCodeRot << 2
        if (self.__levels[self.dataPin]):
            self.prevNextCodeRot = self.prevNextCodeRot | 0x02
        if (self.__levels[self.clockPin]):
            self.prevNextCodeRot = self.prevNextCodeRot | 0x01
        self.prevNextCodeRot = self.prevNextCodeRot & 0x0f

        # check if code is valid using table
        if (self.ROT_ENC_TABLE[self.prevNextCodeRot]):
            self.storageRot = self.storageRot << 4
            self.storageRot = self.storageRot | self.prevNextCodeRot

            if ((self.storageRot & 0xff) == 0x17):
                # valid clockwise rotation
                self.rotaryCallback(True)

            if ((self.storageRot & 0xff) == 0x2b):
                # valid counterclockwise rotation
                self.rotaryCallback(False)

    # filtering and validation of the button
    def __readButton(self) -> None:

        self.prevNextCodeBut = self.prevNextCodeBut << 1
        if (self.__levels[self.buttonPin]):
            self.prevNextCodeBut = self.prevNextCodeBut | 0x1
        self.prevNextCodeBut = self.prevNextCodeBut & 0x3

        # check if code is valid using table
        if (self.BUT_ENC_TABLE[self.prevNextCodeBut]):
            self.storageBut = self.storageBut << 2
            self.storageBut = self.storageBut | self.prevNextCodeBut

            if ((self.storageBut & 0xf) == 0x6):
                # valid button press
                self.buttonCallback(True)

            if ((self.storageBut & 0xf) == 0x9):
                # valid button release
                self.buttonCallback(False)
