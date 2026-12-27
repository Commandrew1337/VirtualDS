"""Platform-independent controller state and input transformation logic."""

from __future__ import annotations

from dataclasses import dataclass, field
import math
from typing import Iterable


XBOX_BUTTONS: tuple[str, ...] = (
    "A",
    "B",
    "X",
    "Y",
    "LB",
    "RB",
    "View",
    "Menu",
    "LS",
    "RS",
    "DPad Up",
    "DPad Down",
    "DPad Left",
    "DPad Right",
)

JOYSTICK_BUTTONS: tuple[str, ...] = tuple(str(number) for number in range(1, 11))


def apply_radial_deadzone(x: float, y: float, deadzone: float, sensitivity: float) -> tuple[float, float]:
    """Apply a radial deadzone and sensitivity to a normalized stick position.

    ``x`` and ``y`` are expected to be in the range -1..1. The result is also
    clamped to that range. Unlike independent axis deadzones, the deadzone is
    based on the distance from the stick center.
    """

    deadzone = max(0.0, min(float(deadzone), 0.99))
    sensitivity = max(0.0, float(sensitivity))
    magnitude = math.hypot(x, y)
    if magnitude <= deadzone or magnitude == 0.0:
        return 0.0, 0.0

    # Remap the usable area so that the first position outside the deadzone
    # starts at zero and the edge of the operating area reaches one.
    remapped = (magnitude - deadzone) / (1.0 - deadzone)
    remapped = min(remapped, 1.0) * sensitivity
    if remapped == 0.0:
        return 0.0, 0.0
    scale = min(remapped / magnitude, 1.0 / magnitude)
    return max(-1.0, min(1.0, x * scale)), max(-1.0, min(1.0, y * scale))


@dataclass
class XboxState:
    left_x: float = 0.0
    left_y: float = 0.0
    right_x: float = 0.0
    right_y: float = 0.0
    left_trigger: float = 0.0
    right_trigger: float = 0.0
    buttons: set[str] = field(default_factory=set)

    def neutralize(self) -> None:
        self.left_x = 0.0
        self.left_y = 0.0
        self.right_x = 0.0
        self.right_y = 0.0
        self.left_trigger = 0.0
        self.right_trigger = 0.0
        self.buttons.clear()

    def set_button(self, name: str, pressed: bool) -> None:
        if name not in XBOX_BUTTONS:
            raise ValueError(f"Unknown Xbox button: {name}")
        if pressed:
            self.buttons.add(name)
        else:
            self.buttons.discard(name)


@dataclass
class JoystickState:
    buttons: set[int] = field(default_factory=set)

    def neutralize(self) -> None:
        self.buttons.clear()

    def set_button(self, number: int, pressed: bool) -> None:
        if number not in range(1, 11):
            raise ValueError(f"Joystick button must be 1..10, got {number}")
        if pressed:
            self.buttons.add(number)
        else:
            self.buttons.discard(number)


def pressed_mask(buttons: Iterable[int], count: int) -> tuple[bool, ...]:
    """Return a stable, index-aligned button state tuple for diagnostics/tests."""

    values = set(buttons)
    return tuple(index in values for index in range(1, count + 1))
