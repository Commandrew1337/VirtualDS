"""Select the correct virtual-device implementation for the host OS."""

from __future__ import annotations

import platform

from .base import ControllerBackend, DeviceStatus
from .unsupported import UnsupportedBackend


def create_backend() -> ControllerBackend:
    operating_system = platform.system()
    if operating_system == "Linux":
        from .linux_uinput import LinuxUInputBackend

        return LinuxUInputBackend()
    if operating_system == "Windows":
        from .windows_vjoy import WindowsVJoyBackend

        # Prefer the vXbox virtual-bus path when it is installed. If the
        # legacy vXbox components are absent, retain the working standard-vJoy
        # fallback that is commonly used with the FRC Driver Station.
        try:
            from .windows_vxbox import WindowsVXboxBackend

            return WindowsVXboxBackend()
        except Exception as vxbox_error:
            backend = WindowsVJoyBackend()
            xbox_status, joystick_status = backend.statuses()
            note = f"vXbox path unavailable ({type(vxbox_error).__name__}: {vxbox_error}); using standard vJoy."
            if xbox_status.created:
                backend._xbox_status = DeviceStatus(  # type: ignore[attr-defined]
                    xbox_status.name,
                    True,
                    f"{xbox_status.message}; {note}",
                )
            else:
                backend._xbox_status = DeviceStatus(  # type: ignore[attr-defined]
                    xbox_status.name,
                    False,
                    xbox_status.message,
                    f"{note} {xbox_status.error or ''}".strip(),
                )
            return backend
    return UnsupportedBackend(
        reason=f"No virtual-device backend is implemented for {operating_system!r}."
    )
