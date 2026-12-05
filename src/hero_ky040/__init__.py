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

"""Driver for the KY-040 rotary encoder on Linux (libgpiod v2), with software debouncing."""

from .encoder import BOARD_TO_BCM, DEFAULT_CHIP_LABEL, Encoder, findGpioChip

__version__ = "2.0.0"

__all__ = ["BOARD_TO_BCM", "DEFAULT_CHIP_LABEL", "Encoder", "findGpioChip", "__version__"]
