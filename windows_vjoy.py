"""Windows backend for the installed vJoy virtual joystick driver.

vJoy is a separately installed, administrator-installed Windows driver. This
module talks to its vJoyInterface.dll through ctypes; it does not use keyboard
emulation or a physical controller. The backend searches the configured vJoy
devices by capabilities instead of assuming that Driver Station port numbers
match vJoy device IDs.
"""

from __future__ import annotations

import ctypes
import ctypes.util
import os
from pathlib import Path
import threading

from ..controller_model import XBOX_BUTTONS, JoystickState, XboxState
from .base import DeviceStatus


HID_USAGE_X = 0x30
HID_USAGE_Y = 0x31
HID_USAGE_Z = 0x32
HID_USAGE_RX = 0x33
HID_USAGE_RY = 0x34
HID_USAGE_RZ = 0x35
HID_USAGE_SL0 = 0x36
HID_USAGE_SL1 = 0x37
ALL_AXES = (
    HID_USAGE_X,
    HID_USAGE_Y,
    HID_USAGE_Z,
    HID_USAGE_RX,
    HID_USAGE_RY,
    HID_USAGE_RZ,
    HID_USAGE_SL0,
    HID_USAGE_SL1,
)
REQUIRED_XBOX_AXES = ALL_AXES[:6]

VJD_STAT_FREE = 1
VJD_STAT_BUSY = 2


def _candidate_dll_paths() -> list[str]:
    paths: list[str] = []
    configured = os.environ.get("VJOY_INTERFACE_DLL")
    if configured:
        paths.append(configured)
    program_roots = [
        os.environ.get("ProgramFiles", r"C:\\Program Files"),
        os.environ.get("ProgramFiles(x86)", r"C:\\Program Files (x86)"),
    ]
    for root in program_roots:
        paths.extend(
            [
                str(Path(root) / "vJoy" / "x64" / "vJoyInterface.dll"),
                str(Path(root) / "vJoy" / "x86" / "vJoyInterface.dll"),
            ]
        )
    found = ctypes.util.find_library("vJoyInterface")
    if found:
        paths.append(found)
    paths.append("vJoyInterface.dll")
    return list(dict.fromkeys(paths))


class _VJoyApi:
    def __init__(self) -> None:
        last_error: Exception | None = None
        self.dll = None
        for candidate in _candidate_dll_paths():
            try:
                self.dll = ctypes.WinDLL(candidate)
                break
            except OSError as exc:
                last_error = exc
        if self.dll is None:
            raise OSError(
                "vJoyInterface.dll was not found. Install vJoy and configure its driver before running the program."
            ) from last_error
        self._bind("vJoyEnabled", ctypes.c_int, [])
        self._bind("GetvJoyVersion", ctypes.c_short, [])
        self._bind("GetVJDStatus", ctypes.c_int, [ctypes.c_uint])
        self._bind("GetVJDButtonNumber", ctypes.c_int, [ctypes.c_uint])
        self._bind("GetVJDAxisExist", ctypes.c_int, [ctypes.c_uint, ctypes.c_uint])
        self._bind("GetVJDDiscPovNumber", ctypes.c_int, [ctypes.c_uint])
        self._bind("GetVJDContPovNumber", ctypes.c_int, [ctypes.c_uint])
        self._bind("AcquireVJD", ctypes.c_int, [ctypes.c_uint])
        self._bind("RelinquishVJD", None, [ctypes.c_uint])
        self._bind("SetBtn", ctypes.c_int, [ctypes.c_int, ctypes.c_uint, ctypes.c_ubyte])
        self._bind("SetAxis", ctypes.c_int, [ctypes.c_long, ctypes.c_uint, ctypes.c_uint])

    def _bind(self, name: str, result_type, argument_types: list) -> None:
        function = getattr(self.dll, name)
        function.restype = result_type
        function.argtypes = argument_types
        setattr(self, name, function)


class WindowsVJoyBackend:
    """Use two configured vJoy devices as the Windows virtual controllers."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._api: _VJoyApi | None = None
        self._xbox_id: int | None = None
        self._joystick_id: int | None = None
        self._xbox_status: DeviceStatus
        self._joystick_status: DeviceStatus
        try:
            self._api = _VJoyApi()
            self._initialize_devices()
        except Exception as exc:
            reason = (
                f"{type(exc).__name__}: {exc} Configure one free vJoy device with at least "
                "6 axes and 14 buttons, and another free device with exactly 10 buttons and no axes."
            )
            self._xbox_status = DeviceStatus("Xbox-compatible controller", False, "Not created", reason)
            self._joystick_status = DeviceStatus("10-button generic joystick", False, "Not created", reason)

    def _initialize_devices(self) -> None:
        assert self._api is not None
        if not self._api.vJoyEnabled():
            raise RuntimeError("The vJoy driver is installed but not enabled")

        xbox_candidates: list[int] = []
        joystick_candidates: list[int] = []
        busy_xbox = False
        busy_joystick = False
        for device_id in range(1, 17):
            status = self._api.GetVJDStatus(device_id)
            button_count = self._api.GetVJDButtonNumber(device_id)
            axis_count = sum(bool(self._api.GetVJDAxisExist(device_id, axis)) for axis in ALL_AXES)
            required_axis_count = sum(
                bool(self._api.GetVJDAxisExist(device_id, axis)) for axis in REQUIRED_XBOX_AXES
            )
            pov_count = self._api.GetVJDDiscPovNumber(device_id) + self._api.GetVJDContPovNumber(device_id)
            if status == VJD_STAT_BUSY:
                if button_count >= 14 and required_axis_count >= 6:
                    busy_xbox = True
                if button_count == 10 and axis_count == 0 and pov_count == 0:
                    busy_joystick = True
                continue
            if status != VJD_STAT_FREE:
                continue
            if button_count >= 14 and required_axis_count >= 6:
                xbox_candidates.append(device_id)
            if button_count == 10 and axis_count == 0 and pov_count == 0:
                joystick_candidates.append(device_id)

        if not xbox_candidates:
            detail = "A suitable Xbox device is busy" if busy_xbox else "No suitable Xbox device is configured"
            raise RuntimeError(detail)
        if not joystick_candidates:
            detail = "A suitable joystick device is busy" if busy_joystick else "No suitable 10-button device is configured"
            raise RuntimeError(detail)

        self._xbox_id = xbox_candidates[0]
        self._joystick_id = joystick_candidates[0]
        if not self._api.AcquireVJD(self._xbox_id):
            self._xbox_id = None
            raise RuntimeError("vJoy refused ownership of the Xbox-compatible device")
        if not self._api.AcquireVJD(self._joystick_id):
            self._api.RelinquishVJD(self._xbox_id)
            self._xbox_id = None
            self._joystick_id = None
            raise RuntimeError("vJoy refused ownership of the 10-button joystick device")

        version = self._api.GetvJoyVersion()
        self._xbox_status = DeviceStatus(
            "Xbox-compatible controller",
            True,
            f"Created through vJoy device {self._xbox_id} (vJoy {version >> 8}.{version & 0xFF}; DirectInput)",
        )
        self._joystick_status = DeviceStatus(
            "10-button generic joystick",
            True,
            f"Created through vJoy device {self._joystick_id} (DirectInput)",
        )

    def statuses(self) -> tuple[DeviceStatus, DeviceStatus]:
        return self._xbox_status, self._joystick_status

    @staticmethod
    def _axis(value: float) -> int:
        return max(0, min(32767, round((float(value) + 1.0) * 16383.5)))

    @staticmethod
    def _trigger(value: float) -> int:
        return max(0, min(32767, round(float(value) * 32767)))

    def update_xbox(self, state: XboxState) -> None:
        with self._lock:
            if self._api is None or self._xbox_id is None:
                return
            values = {
                HID_USAGE_X: self._axis(state.left_x),
                HID_USAGE_Y: self._axis(state.left_y),
                HID_USAGE_Z: self._trigger(state.left_trigger),
                HID_USAGE_RX: self._axis(state.right_x),
                HID_USAGE_RY: self._axis(state.right_y),
                HID_USAGE_RZ: self._trigger(state.right_trigger),
            }
            for axis, value in values.items():
                self._api.SetAxis(value, self._xbox_id, axis)
            for index, name in enumerate(XBOX_BUTTONS, start=1):
                self._api.SetBtn(int(name in state.buttons), self._xbox_id, index)

    def update_joystick(self, state: JoystickState) -> None:
        with self._lock:
            if self._api is None or self._joystick_id is None:
                return
            for number in range(1, 11):
                self._api.SetBtn(int(number in state.buttons), self._joystick_id, number)

    def release_all(self) -> None:
        self.update_xbox(XboxState())
        self.update_joystick(JoystickState())

    def close(self) -> None:
        with self._lock:
            self.release_all()
            if self._api is not None:
                if self._xbox_id is not None:
                    self._api.RelinquishVJD(self._xbox_id)
                if self._joystick_id is not None:
                    self._api.RelinquishVJD(self._joystick_id)
            self._xbox_id = None
            self._joystick_id = None


class WindowsVJoyJoystickBackend:
    """Own only a configured vJoy device with exactly 10 buttons and no axes."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._api = _VJoyApi()
        self._device_id: int | None = None
        self._status: DeviceStatus
        try:
            self._initialize_device()
        except Exception:
            self.close()
            raise

    def _initialize_device(self) -> None:
        if not self._api.vJoyEnabled():
            raise RuntimeError("The vJoy driver is installed but not enabled")
        for device_id in range(1, 17):
            if self._api.GetVJDStatus(device_id) != VJD_STAT_FREE:
                continue
            button_count = self._api.GetVJDButtonNumber(device_id)
            axis_count = sum(bool(self._api.GetVJDAxisExist(device_id, axis)) for axis in ALL_AXES)
            pov_count = self._api.GetVJDDiscPovNumber(device_id) + self._api.GetVJDContPovNumber(device_id)
            if button_count == 10 and axis_count == 0 and pov_count == 0:
                if not self._api.AcquireVJD(device_id):
                    continue
                self._device_id = device_id
                self._status = DeviceStatus(
                    "10-button generic joystick",
                    True,
                    f"Created through vJoy device {device_id} (DirectInput)",
                )
                return
        raise RuntimeError("No free vJoy device has exactly 10 buttons, no axes, and no POV hat")

    @property
    def status(self) -> DeviceStatus:
        return self._status

    def update_joystick(self, state: JoystickState) -> None:
        with self._lock:
            if self._device_id is None:
                return
            for number in range(1, 11):
                self._api.SetBtn(int(number in state.buttons), self._device_id, number)

    def release_all(self) -> None:
        self.update_joystick(JoystickState())

    def close(self) -> None:
        with self._lock:
            self.release_all()
            if self._device_id is not None:
                self._api.RelinquishVJD(self._device_id)
                self._device_id = None
