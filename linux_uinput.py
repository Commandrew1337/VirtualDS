"""Linux virtual-device backend implemented directly with ``/dev/uinput``.

This module deliberately uses only the Python standard library. It does not
poll physical devices and it does not create keyboard devices. The two uinput
devices are written only from state changes received from the Tkinter GUI.
"""

from __future__ import annotations

import errno
import fcntl
import os
import struct
import threading
from typing import Iterable

from ..controller_model import JOYSTICK_BUTTONS, XBOX_BUTTONS, JoystickState, XboxState
from .base import DeviceStatus


EV_SYN = 0x00
EV_KEY = 0x01
EV_ABS = 0x03
SYN_REPORT = 0

# Linux input event codes.
ABS_X = 0x00
ABS_Y = 0x01
ABS_Z = 0x02
ABS_RX = 0x03
ABS_RY = 0x04
ABS_RZ = 0x05

BTN_SOUTH = 0x130  # A
BTN_EAST = 0x131  # B
BTN_NORTH = 0x133  # Y
BTN_WEST = 0x134  # X
BTN_TL = 0x136
BTN_TR = 0x137
BTN_SELECT = 0x13a
BTN_START = 0x13b
BTN_THUMBL = 0x13d
BTN_THUMBR = 0x13e
BTN_DPAD_UP = 0x220
BTN_DPAD_DOWN = 0x221
BTN_DPAD_LEFT = 0x222
BTN_DPAD_RIGHT = 0x223
BTN_0 = 0x100

BUS_USB = 0x03


def _uinput_preflight_error() -> str | None:
    """Return an actionable setup message, or ``None`` when uinput is usable."""

    module_loaded = os.path.exists("/sys/module/uinput")
    device_exists = os.path.exists("/dev/uinput")

    if not module_loaded and not device_exists:
        return (
            "The Linux uinput kernel module is not loaded. Run this command, "
            "then restart the program: sudo modprobe uinput"
        )
    if not device_exists:
        return (
            "The uinput module appears loaded, but /dev/uinput is missing. "
            "Run: sudo modprobe uinput, then check the system's udev rules."
        )
    if not os.access("/dev/uinput", os.W_OK):
        return (
            "/dev/uinput exists but is not writable by this user. Add the user "
            "to the group owning /dev/uinput, then log out and back in."
        )
    return None


def _ioc(direction: int, type_: int, number: int, size: int) -> int:
    return (direction << 30) | (type_ << 8) | number | (size << 16)


def _iow(type_: str, number: int, size: int) -> int:
    return _ioc(1, ord(type_), number, size)


def _io(type_: str, number: int) -> int:
    return _ioc(0, ord(type_), number, 0)


UI_SET_EVBIT = _iow("U", 100, struct.calcsize("i"))
UI_SET_KEYBIT = _iow("U", 101, struct.calcsize("i"))
UI_SET_ABSBIT = _iow("U", 103, struct.calcsize("i"))
UI_DEV_CREATE = _io("U", 1)
UI_DEV_DESTROY = _io("U", 2)


def _input_event(event_type: int, code: int, value: int) -> bytes:
    # input_event is timeval + type + code + value. Using native long fields
    # keeps the layout correct on both 32-bit and 64-bit Linux.
    return struct.pack("@llHHi", 0, 0, event_type, code, int(value))


def _uinput_user_dev(name: str, vendor: int, product: int, abs_ranges: dict[int, tuple[int, int]]) -> bytes:
    encoded_name = name.encode("utf-8")[:79] + b"\0"
    encoded_name = encoded_name.ljust(80, b"\0")
    identity = struct.pack("HHHHI", BUS_USB, vendor, product, 1, 0)
    absmax = [0] * 64
    absmin = [0] * 64
    absfuzz = [0] * 64
    absflat = [0] * 64
    for code, (minimum, maximum) in abs_ranges.items():
        absmin[code] = minimum
        absmax[code] = maximum
    return (
        encoded_name
        + identity
        + struct.pack("I", 0)
        + struct.pack("64i", *absmax)
        + struct.pack("64i", *absmin)
        + struct.pack("64i", *absfuzz)
        + struct.pack("64i", *absflat)
    )


class _UInputDevice:
    def __init__(
        self,
        name: str,
        vendor: int,
        product: int,
        key_codes: Iterable[int],
        abs_ranges: dict[int, tuple[int, int]] | None = None,
    ) -> None:
        self.name = name
        self.fd = os.open("/dev/uinput", os.O_WRONLY | os.O_NONBLOCK)
        self._closed = False
        try:
            fcntl.ioctl(self.fd, UI_SET_EVBIT, EV_KEY)
            for code in key_codes:
                fcntl.ioctl(self.fd, UI_SET_KEYBIT, code)
            abs_ranges = abs_ranges or {}
            if abs_ranges:
                fcntl.ioctl(self.fd, UI_SET_EVBIT, EV_ABS)
                for code in abs_ranges:
                    fcntl.ioctl(self.fd, UI_SET_ABSBIT, code)
            os.write(
                self.fd,
                _uinput_user_dev(name, vendor, product, abs_ranges),
            )
            fcntl.ioctl(self.fd, UI_DEV_CREATE)
        except Exception:
            os.close(self.fd)
            self._closed = True
            raise

    def emit(self, events: Iterable[tuple[int, int, int]], sync: bool = True) -> None:
        if self._closed:
            return
        payload = b"".join(_input_event(*event) for event in events)
        if sync:
            payload += _input_event(EV_SYN, SYN_REPORT, 0)
        try:
            os.write(self.fd, payload)
        except OSError as exc:
            # A device disappearing during shutdown should not prevent the
            # remainder of the application from closing cleanly.
            if exc.errno not in (errno.ENODEV, errno.EBADF):
                raise

    def close(self) -> None:
        if self._closed:
            return
        try:
            fcntl.ioctl(self.fd, UI_DEV_DESTROY)
        finally:
            os.close(self.fd)
            self._closed = True


_XBOX_CODES = {
    "A": BTN_SOUTH,
    "B": BTN_EAST,
    "X": BTN_WEST,
    "Y": BTN_NORTH,
    "LB": BTN_TL,
    "RB": BTN_TR,
    "View": BTN_SELECT,
    "Menu": BTN_START,
    "LS": BTN_THUMBL,
    "RS": BTN_THUMBR,
    "DPad Up": BTN_DPAD_UP,
    "DPad Down": BTN_DPAD_DOWN,
    "DPad Left": BTN_DPAD_LEFT,
    "DPad Right": BTN_DPAD_RIGHT,
}


class LinuxUInputBackend:
    """Create one Xbox-shaped evdev device and one button-only joystick."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._xbox: _UInputDevice | None = None
        self._joystick: _UInputDevice | None = None
        self._preflight_error = _uinput_preflight_error()
        if self._preflight_error:
            self._xbox_status = self._unavailable_status("Xbox-compatible controller")
            self._joystick_status = self._unavailable_status("10-button generic joystick")
        else:
            self._xbox_status = self._create_xbox()
            self._joystick_status = self._create_joystick()

    def _unavailable_status(self, name: str) -> DeviceStatus:
        return DeviceStatus(name, False, "Not created", self._preflight_error)

    def _create_xbox(self) -> DeviceStatus:
        try:
            self._xbox = _UInputDevice(
                "FRC Virtual Xbox Controller",
                vendor=0x1209,
                product=0xF1C1,
                key_codes=(_XBOX_CODES[name] for name in XBOX_BUTTONS),
                abs_ranges={
                    ABS_X: (-32768, 32767),
                    ABS_Y: (-32768, 32767),
                    ABS_RX: (-32768, 32767),
                    ABS_RY: (-32768, 32767),
                    ABS_Z: (0, 255),
                    ABS_RZ: (0, 255),
                },
            )
            return DeviceStatus("Xbox-compatible controller", True, "Created via Linux uinput")
        except Exception as exc:
            return DeviceStatus(
                "Xbox-compatible controller",
                False,
                "Not created",
                f"{type(exc).__name__}: {exc}. Check that /dev/uinput exists and is writable.",
            )

    def _create_joystick(self) -> DeviceStatus:
        try:
            self._joystick = _UInputDevice(
                "FRC Virtual 10-Button Joystick",
                vendor=0x1209,
                product=0xF1C2,
                key_codes=(BTN_0 + number for number in range(10)),
            )
            return DeviceStatus("10-button generic joystick", True, "Created via Linux uinput")
        except Exception as exc:
            return DeviceStatus(
                "10-button generic joystick",
                False,
                "Not created",
                f"{type(exc).__name__}: {exc}. Check that /dev/uinput exists and is writable.",
            )

    def statuses(self) -> tuple[DeviceStatus, DeviceStatus]:
        return self._xbox_status, self._joystick_status

    @staticmethod
    def _axis(value: float) -> int:
        return max(-32768, min(32767, round(float(value) * 32767)))

    @staticmethod
    def _trigger(value: float) -> int:
        return max(0, min(255, round(float(value) * 255)))

    def update_xbox(self, state: XboxState) -> None:
        with self._lock:
            if self._xbox is None:
                return
            events = [
                (EV_ABS, ABS_X, self._axis(state.left_x)),
                (EV_ABS, ABS_Y, self._axis(state.left_y)),
                (EV_ABS, ABS_RX, self._axis(state.right_x)),
                (EV_ABS, ABS_RY, self._axis(state.right_y)),
                (EV_ABS, ABS_Z, self._trigger(state.left_trigger)),
                (EV_ABS, ABS_RZ, self._trigger(state.right_trigger)),
            ]
            for name, code in _XBOX_CODES.items():
                events.append((EV_KEY, code, int(name in state.buttons)))
            self._xbox.emit(events)

    def update_joystick(self, state: JoystickState) -> None:
        with self._lock:
            if self._joystick is None:
                return
            self._joystick.emit(
                (EV_KEY, BTN_0 + number - 1, int(number in state.buttons))
                for number in range(1, 11)
            )

    def release_all(self) -> None:
        self.update_xbox(XboxState())
        self.update_joystick(JoystickState())

    def close(self) -> None:
        with self._lock:
            self.release_all()
            if self._xbox is not None:
                self._xbox.close()
                self._xbox = None
            if self._joystick is not None:
                self._joystick.close()
                self._joystick = None
