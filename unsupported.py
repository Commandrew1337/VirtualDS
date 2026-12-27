"""Explicit failure backend used when the required native backend is absent."""

from __future__ import annotations

from ..controller_model import JoystickState, XboxState
from .base import DeviceStatus


class UnsupportedBackend:
    def __init__(self, reason: str) -> None:
        self.reason = reason

    def statuses(self) -> tuple[DeviceStatus, DeviceStatus]:
        return (
            DeviceStatus("Xbox-compatible controller", False, "Unavailable", self.reason),
            DeviceStatus("10-button generic joystick", False, "Unavailable", self.reason),
        )

    def update_xbox(self, state: XboxState) -> None:
        return

    def update_joystick(self, state: JoystickState) -> None:
        return

    def release_all(self) -> None:
        return

    def close(self) -> None:
        return
