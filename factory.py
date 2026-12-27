"""Select the correct virtual-device implementation for the host OS."""

from __future__ import annotations

import platform

from .base import ControllerBackend
from .unsupported import UnsupportedBackend


def create_backend() -> ControllerBackend:
    operating_system = platform.system()
    if operating_system == "Linux":
        from .linux_uinput import LinuxUInputBackend

        return LinuxUInputBackend()
    if operating_system == "Windows":
        from .windows_vhf import WindowsVhfBackend

        return WindowsVhfBackend()
    return UnsupportedBackend(
        reason=f"No virtual-device backend is implemented for {operating_system!r}."
    )
