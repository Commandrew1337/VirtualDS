"""Backend interfaces shared by the GUI and platform implementations."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from ..controller_model import JoystickState, XboxState


@dataclass(frozen=True)
class DeviceStatus:
    name: str
    created: bool
    message: str
    error: str | None = None


class ControllerBackend(Protocol):
    def statuses(self) -> tuple[DeviceStatus, DeviceStatus]: ...

    def update_xbox(self, state: XboxState) -> None: ...

    def update_joystick(self, state: JoystickState) -> None: ...

    def release_all(self) -> None: ...

    def close(self) -> None: ...
