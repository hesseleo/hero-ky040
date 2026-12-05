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

import time

from hero_ky040 import Encoder

# encoder pins as header (BOARD) pin numbers: GPIO5, GPIO6, GPIO13
PIN_CLK = 29
PIN_DT = 31
PIN_SW = 33

# callback function for encoder rotation
def encoderRotationCallback(clockwise: bool) -> None:
    if (clockwise):
        print ("ENCODER: Clockwise")
    else:
        print ("ENCODER: Counterclockwise")

# callback function for encoder button
def encoderButtonCallback(pressed: bool) -> None:
    if (pressed):
        print ("ENCODER: Button pressed")
    else:
        print ("ENCODER: Button released")

# main program
if __name__ == '__main__':

    print('Running. Press CTRL-C to exit.')

    # create the encoder; the with block releases the GPIO lines at the end
    with Encoder(PIN_CLK, PIN_DT, PIN_SW, encoderRotationCallback, encoderButtonCallback, "BOARD"):
        try:
            # the callbacks run in the event thread of the encoder, time for something else here
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            pass
