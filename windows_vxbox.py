"""Preferred Windows Xbox-style backend using the legacy vXbox/vGen API.

The vXbox API creates a virtual Xbox controller through a separately installed
ScpVBus/vXbox virtual bus. The program uses it when the required DLL and bus
are present, while the second controller remains a standard vJoy device.
"""

from __future__ import annotations

import ctypes
import ctypes.util
import os
from pathlib import Path
import threading

from ..controller_model import XBOX_BUTTONS, JoystickState, XboxState
from .base import DeviceStatus
from .windows_vjoy import WindowsVJoyJoystickBackend


DPAD_UP = 0x01
DPAD_DOWN = 0x02
DPAD_LEFT = 0x04
DPAD_RIGHT = 0x08


def _candidate_dll_paths() -> list[str]:
    paths: list[str] = []
    for variable in ("VGEN_INTERFACE_DLL", "VBOX_INTERFACE_DLL"):
        configured = os.environ.get(variable)
        if configured:
            paths.append(configured)
    roots = [
        os.environ.get("ProgramFiles", r"C:\\Program Files"),
        os.environ.get("ProgramFiles(x86)", r"C:\\Program Files (x86)"),
    ]
    for root in roots:
        for directory in ("vJoy\\x64", "vJoy\\x86", "vXboxInterface\\x64", "vXboxInterface\\x86"):
            base = Path(root) / directory
            paths.extend([str(base / "vGenInterface.dll"), str(base / "vXboxInterface.dll")])
    found = ctypes.util.find_library("vGenInterface")
    if found:
        paths.append(found)
    found = ctypes.util.find_library("vXboxInterface")
    if found:
        paths.append(found)
    paths.extend(["vGenInterface.dll", "vXboxInterface.dll", "vXboxInterface-x64.dll"])
    return list(dict.fromkeys(paths))


class _VXboxApi:
    def __init__(self) -> None:
        self.dll = None
        last_error: Exception | None = None
        for candidate in _candidate_dll_paths():
            try:
                self.dll = ctypes.WinDLL(candidate)
                break
            except OSError as exc:
                last_error = exc
        if self.dll is None:
            raise OSError(
                "vGenInterface.dll or vXboxInterface.dll was not found"
            ) from last_error
        self._bind("isVBusExist", ctypes.c_uint, [])
        self._bind("PlugInNext", ctypes.c_uint, [ctypes.POINTER(ctypes.c_uint)])
        self._bind("UnPlugForce", ctypes.c_uint, [ctypes.c_uint])
        self._bind("ResetController", ctypes.c_uint, [ctypes.c_uint])
        self._bind("SetButton", ctypes.c_uint, [ctypes.c_uint, ctypes.c_ushort, ctypes.c_int])
        self._bind("SetTriggerL", ctypes.c_uint, [ctypes.c_uint, ctypes.c_ubyte])
        self._bind("SetTriggerR", ctypes.c_uint, [ctypes.c_uint, ctypes.c_ubyte])
        self._bind("SetAxisLx", ctypes.c_uint, [ctypes.c_uint, ctypes.c_short])
        self._bind("SetAxisLy", ctypes.c_uint, [ctypes.c_uint, ctypes.c_short])
        self._bind("SetAxisRx", ctypes.c_uint, [ctypes.c_uint, ctypes.c_short])
        self._bind("SetAxisRy", ctypes.c_uint, [ctypes.c_uint, ctypes.c_short])
        self._bind("SetDpad", ctypes.c_uint, [ctypes.c_uint, ctypes.c_ubyte])

    def _bind(self, name: str, result_type, argument_types: list) -> None:
        function = getattr(self.dll, name)
        function.restype = result_type
        function.argtypes = argument_types
        setattr(self, name, function)


class WindowsVXboxBackend:
    """Use vXbox for the first controller and vJoy for the generic joystick."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._api: _VXboxApi | None = None
        self._user_index: int | None = None
        self._joystick = None
        try:
            self._joystick = WindowsVJoyJoystickBackend()
            self._api = _VXboxApi()
            # The vXbox API returns STATUS_SUCCESS (0) when the bus exists.
            if self._api.isVBusExist() != 0:
                raise RuntimeError("The vXbox virtual bus is not installed or is not running")
            user_index = ctypes.c_uint(0)
            result = self._api.PlugInNext(ctypes.byref(user_index))
            if result != 0:
                raise RuntimeError(f"vXbox PlugInNext failed with status {result}")
            self._user_index = user_index.value
            self._xbox_status = DeviceStatus(
                "Xbox-compatible controller",
                True,
                f"Created through vXbox virtual bus (controller slot {self._user_index})",
            )
            self._joystick_status = self._joystick.status
        except Exception:
            if self._api is not None and self._user_index is not None:
                self._api.UnPlugForce(self._user_index)
            if self._joystick is not None:
                self._joystick.close()
            raise

    def statuses(self) -> tuple[DeviceStatus, DeviceStatus]:
        return self._xbox_status, self._joystick_status

    @staticmethod
    def _stick(value: float) -> int:
        return max(-32768, min(32767, round(float(value) * 32767)))

    @staticmethod
    def _dpad(buttons: set[str]) -> int:
        value = 0
        if "DPad Up" in buttons:
            value |= DPAD_UP
        if "DPad Down" in buttons:
            value |= DPAD_DOWN
        if "DPad Left" in buttons:
            value |= DPAD_LEFT
        if "DPad Right" in buttons:
            value |= DPAD_RIGHT
        return value

    def update_xbox(self, state: XboxState) -> None:
        with self._lock:
            if self._api is None or self._user_index is None:
                return
            user_index = self._user_index
            self._api.SetAxisLx(user_index, self._stick(state.left_x))
            self._api.SetAxisLy(user_index, self._stick(state.left_y))
            self._api.SetAxisRx(user_index, self._stick(state.right_x))
            self._api.SetAxisRy(user_index, self._stick(state.right_y))
            self._api.SetTriggerL(user_index, max(0, min(255, round(state.left_trigger * 255))))
            self._api.SetTriggerR(user_index, max(0, min(255, round(state.right_trigger * 255))))
            for button_number, name in enumerate(XBOX_BUTTONS[:10], start=1):
                self._api.SetButton(user_index, button_number, int(name in state.buttons))
            self._api.SetDpad(user_index, self._dpad(state.buttons))

    def update_joystick(self, state: JoystickState) -> None:
        if self._joystick is not None:
            self._joystick.update_joystick(state)

    def release_all(self) -> None:
        self.update_xbox(XboxState())
        if self._joystick is not None:
            self._joystick.release_all()

    def close(self) -> None:
        with self._lock:
            try:
                self.release_all()
            finally:
                if self._api is not None and self._user_index is not None:
                    self._api.UnPlugForce(self._user_index)
                if self._joystick is not None:
                    self._joystick.close()
                self._user_index = None
