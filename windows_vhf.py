"""Windows backend boundary.

The Windows Virtual HID Framework is a kernel-driver framework. A Python GUI
cannot create a genuine XInput device by writing to a normal user-mode HID
handle. This module therefore expects an optional, separately installed,
signed native bridge named ``virtual_frc_windows_bridge``. The bridge must
implement the documented functions in ``WINDOWS_BACKEND.md``. Without it the
application reports an explicit initialization failure instead of presenting
an ordinary HID device as falsely XInput-compatible.
"""

from __future__ import annotations

from importlib import import_module

from ..controller_model import JoystickState, XboxState
from .base import DeviceStatus


class WindowsVhfBackend:
    def __init__(self) -> None:
        self._bridge = None
        self._xbox_status: DeviceStatus
        self._joystick_status: DeviceStatus
        try:
            self._bridge = import_module("virtual_frc_windows_bridge")
            self._bridge.initialize()
            self._xbox_status = DeviceStatus(
                "Xbox-compatible controller", True, "Created by installed Windows HID bridge"
            )
            self._joystick_status = DeviceStatus(
                "10-button generic joystick", True, "Created by installed Windows HID bridge"
            )
        except Exception as exc:
            reason = (
                "Windows backend unavailable. Install the signed native VHF bridge described "
                f"in WINDOWS_BACKEND.md. {type(exc).__name__}: {exc}"
            )
            self._xbox_status = DeviceStatus("Xbox-compatible controller", False, "Not created", reason)
            self._joystick_status = DeviceStatus("10-button generic joystick", False, "Not created", reason)

    def statuses(self) -> tuple[DeviceStatus, DeviceStatus]:
        return self._xbox_status, self._joystick_status

    def update_xbox(self, state: XboxState) -> None:
        if self._bridge is not None:
            self._bridge.update_xbox(state)

    def update_joystick(self, state: JoystickState) -> None:
        if self._bridge is not None:
            self._bridge.update_joystick(state)

    def release_all(self) -> None:
        if self._bridge is not None:
            self._bridge.release_all()

    def close(self) -> None:
        if self._bridge is not None:
            self._bridge.close()
