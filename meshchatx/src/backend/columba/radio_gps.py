# SPDX-License-Identifier: MPL-2.0
"""Finds this computer's position, taken only from a GPS inside a connected radio.

RNode Firmware Community Edition sends the position of a radio's GPS as KISS
command 0xA0, every few seconds while it has one. Reticulum skips commands it
does not know, so the bytes are watched on their way to it. Nothing is sent to
the radio, and Reticulum sees exactly what it would have seen.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass

from RNS.Interfaces.RNodeInterface import KISS, RNodeInterface

CMD_GPS = 0xA0
GPS_LATITUDE, GPS_LONGITUDE = 0x00, 0x01
FRAME_BYTES = 5  # Which half it is, then a signed 32 bit number of microdegrees.
# The firmware sends one every 5 seconds. Longer than this and the GPS or the
# radio is gone, and an old position must not pass for a current one.
FRESH_SECONDS = 60
# The two halves come together. Halves further apart belong to different places.
PAIR_SECONDS = 3


@dataclass(frozen=True)
class Position:
    lat: float
    lon: float
    at: float
    radio: str


class _Finder:
    """Follows the KISS framing and keeps only GPS frames."""

    def __init__(self, on_position):
        self.on_position = on_position
        self.frame: bytearray | None = None
        self.command: int | None = None
        self.escaped = False
        self.latitude: tuple[int, float] | None = None

    def feed(self, byte: int) -> None:
        if byte == KISS.FEND:
            if self.command == CMD_GPS and len(self.frame) == FRAME_BYTES:
                self._half(bytes(self.frame))
            self.command, self.frame, self.escaped = None, bytearray(), False
        elif self.frame is None:
            return  # Joined in the middle of something.
        elif self.command is None:
            self.command = byte
        elif self.command == CMD_GPS and len(self.frame) <= FRAME_BYTES:
            if byte == KISS.FESC:
                self.escaped = True
                return
            if self.escaped:
                byte = {KISS.TFEND: KISS.FEND, KISS.TFESC: KISS.FESC}.get(byte, byte)
                self.escaped = False
            self.frame.append(byte)

    def _half(self, frame: bytes) -> None:
        value = int.from_bytes(frame[1:], "big", signed=True)
        now = time.monotonic()
        if frame[0] == GPS_LATITUDE:
            self.latitude = (value, now)
        elif frame[0] == GPS_LONGITUDE and self.latitude is not None:
            latitude, heard = self.latitude
            self.latitude = None
            if now - heard <= PAIR_SECONDS:
                self.on_position(latitude / 1e6, value / 1e6)


class _Listening:
    """The radio's connection, with every byte read from it also shown to a finder."""

    def __init__(self, connection, finder: _Finder):
        self._connection = connection
        self._finder = finder

    def read(self, *args, **kwargs):
        data = self._connection.read(*args, **kwargs)
        for byte in data or b"":
            self._finder.feed(byte)
        return data

    def __getattr__(self, name):
        return getattr(self._connection, name)


_lock = threading.Lock()
_positions: dict[int, tuple[Position, float, object]] = {}


def _heard(interface, lat: float, lon: float) -> None:
    if not (-90 <= lat <= 90 and -180 <= lon <= 180) or (lat == 0 and lon == 0):
        return
    position = Position(lat, lon, time.time(), str(getattr(interface, "name", "Radio")))
    with _lock:
        _positions[id(interface)] = (position, time.monotonic(), interface)


def current() -> Position | None:
    """Where a connected radio's GPS says it is, or None."""
    now = time.monotonic()
    with _lock:
        for key, (_, heard, interface) in list(_positions.items()):
            if now - heard > FRESH_SECONDS or not getattr(interface, "online", False):
                del _positions[key]
        newest = max(_positions.values(), key=lambda entry: entry[1], default=None)
    return newest[0] if newest else None


def install() -> None:
    """Listen to every radio opened from now on. Call before starting Reticulum."""
    original = RNodeInterface.readLoop
    if getattr(original, "listens_for_gps", False):
        return

    def read_loop(self):
        if not isinstance(self.serial, _Listening):
            finder = _Finder(lambda lat, lon: _heard(self, lat, lon))
            self.serial = _Listening(self.serial, finder)
        return original(self)

    read_loop.listens_for_gps = True
    RNodeInterface.readLoop = read_loop
