"""Mouse-only Tkinter widgets used by the controller window."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable


BG = "#20242b"
PANEL = "#272d36"
BUTTON = "#303844"
BUTTON_ACTIVE = "#1677a8"
ACCENT = "#53b7e8"
TEXT = "#e9edf2"


class MomentaryButton(tk.Canvas):
    """A button active only while one or more mouse buttons are held."""

    def __init__(
        self,
        parent: tk.Misc,
        label: str,
        callback: Callable[[bool], None],
        width: int = 62,
        height: int = 36,
    ) -> None:
        super().__init__(
            parent,
            width=width,
            height=height,
            bg=BG,
            highlightthickness=0,
            bd=0,
            takefocus=0,
        )
        self._width = width
        self._height = height
        self._label = label
        self._callback = callback
        self._held_mouse_buttons: set[int] = set()
        self._active = False
        for number in (1, 2, 3):
            self.bind(
                f"<ButtonPress-{number}>",
                lambda event, button=number: self._press(button),
            )
            self.bind(
                f"<ButtonRelease-{number}>",
                lambda event, button=number: self._release(button),
            )
        self.bind("<Configure>", lambda event: self._draw())
        self._draw()

    def _press(self, button: int) -> str:
        self._held_mouse_buttons.add(button)
        self._set_active(True)
        return "break"

    def _release(self, button: int) -> str:
        self._held_mouse_buttons.discard(button)
        self._set_active(bool(self._held_mouse_buttons))
        return "break"

    def _set_active(self, active: bool) -> None:
        if active == self._active:
            return
        self._active = active
        self._draw()
        self._callback(active)

    def _draw(self) -> None:
        width = max(self._width, self.winfo_width())
        height = max(self._height, self.winfo_height())
        self.delete("all")
        fill = BUTTON_ACTIVE if self._active else BUTTON
        outline = "#73d5ff" if self._active else "#566273"
        self.create_rectangle(
            2,
            2,
            width - 2,
            height - 2,
            fill=fill,
            outline=outline,
            width=2 if self._active else 1,
        )
        self.create_text(width / 2, height / 2, text=self._label, fill=TEXT, font=("Arial", 9))

    def force_release(self) -> None:
        self._held_mouse_buttons.clear()
        self._set_active(False)


class MouseOnlySlider(tk.Canvas):
    """A horizontal slider controlled only by mouse click and drag."""

    def __init__(
        self,
        parent: tk.Misc,
        minimum: float,
        maximum: float,
        value: float,
        callback: Callable[[float], None],
        width: int = 190,
        height: int = 28,
    ) -> None:
        super().__init__(
            parent,
            width=width,
            height=height,
            bg=BG,
            highlightthickness=0,
            bd=0,
            takefocus=0,
        )
        self._width = width
        self._height = height
        self.minimum = float(minimum)
        self.maximum = float(maximum)
        self.value = float(value)
        self._callback = callback
        self._dragging = False
        self.bind("<ButtonPress-1>", self._press)
        self.bind("<B1-Motion>", self._move)
        self.bind("<ButtonRelease-1>", self._release)
        self.bind("<Configure>", lambda event: self._draw())
        self._draw()

    def _press(self, event) -> str:
        self._dragging = True
        self._set_from_x(event.x)
        return "break"

    def _move(self, event) -> str:
        if self._dragging:
            self._set_from_x(event.x)
        return "break"

    def _release(self, event) -> str:
        self._dragging = False
        self._set_from_x(event.x)
        return "break"

    def _set_from_x(self, x: float) -> None:
        margin = 9.0
        usable = max(1.0, self.winfo_width() - 2 * margin)
        fraction = max(0.0, min(1.0, (float(x) - margin) / usable))
        self.set(self.minimum + fraction * (self.maximum - self.minimum))

    def set(self, value: float, notify: bool = True) -> None:
        value = max(self.minimum, min(self.maximum, float(value)))
        changed = value != self.value
        self.value = value
        self._draw()
        if notify and changed:
            self._callback(value)

    def _draw(self) -> None:
        width = max(self._width, self.winfo_width())
        height = max(self._height, self.winfo_height())
        self.delete("all")
        margin = 9.0
        center_y = height / 2
        self.create_line(margin, center_y, width - margin, center_y, fill="#3a4350", width=6)
        fraction = 0.0 if self.maximum == self.minimum else (
            (self.value - self.minimum) / (self.maximum - self.minimum)
        )
        handle_x = margin + fraction * (width - 2 * margin)
        self.create_oval(
            handle_x - 7,
            center_y - 7,
            handle_x + 7,
            center_y + 7,
            fill=ACCENT,
            outline="#d3f2ff",
        )


class StickWidget(tk.Canvas):
    """Circular click-and-drag area for one analog stick."""

    def __init__(
        self,
        parent: tk.Misc,
        title: str,
        callback: Callable[[float, float], None],
        width: int = 155,
        height: int = 155,
    ) -> None:
        super().__init__(
            parent,
            width=width,
            height=height,
            bg=BG,
            highlightthickness=0,
            bd=0,
            takefocus=0,
        )
        self._width = width
        self._height = height
        self.title = title
        self._callback = callback
        self.x = 0.0
        self.y = 0.0
        self._dragging = False
        self.bind("<ButtonPress-1>", self._press)
        self.bind("<B1-Motion>", self._move)
        self.bind("<ButtonRelease-1>", self._release)
        self.bind("<Configure>", lambda event: self._draw())
        self._draw()

    def _press(self, event) -> str:
        self._dragging = True
        self._set_from_position(event.x, event.y)
        return "break"

    def _move(self, event) -> str:
        if self._dragging:
            self._set_from_position(event.x, event.y)
        return "break"

    def _release(self, event) -> str:
        self._dragging = False
        self.set_position(0.0, 0.0)
        return "break"

    def _set_from_position(self, x: float, y: float) -> None:
        center_x = self.winfo_width() / 2.0
        center_y = self.winfo_height() / 2.0
        radius = max(1.0, min(self.winfo_width(), self.winfo_height()) / 2.0 - 14.0)
        normalized_x = max(-1.0, min(1.0, (float(x) - center_x) / radius))
        normalized_y = max(-1.0, min(1.0, (float(y) - center_y) / radius))
        magnitude = (normalized_x**2 + normalized_y**2) ** 0.5
        if magnitude > 1.0:
            normalized_x /= magnitude
            normalized_y /= magnitude
        self.set_position(normalized_x, normalized_y)

    def set_position(self, x: float, y: float, notify: bool = True) -> None:
        self.x = max(-1.0, min(1.0, float(x)))
        self.y = max(-1.0, min(1.0, float(y)))
        self._draw()
        if notify:
            self._callback(self.x, self.y)

    def _draw(self) -> None:
        width = max(self._width, self.winfo_width())
        height = max(self._height, self.winfo_height())
        self.delete("all")
        center_x = width / 2.0
        center_y = height / 2.0
        radius = max(1.0, min(width, height) / 2.0 - 14.0)
        self.create_oval(
            center_x - radius,
            center_y - radius,
            center_x + radius,
            center_y + radius,
            fill="#090b0e",
            outline="#606a78",
            width=2,
        )
        self.create_line(center_x - radius, center_y, center_x + radius, center_y, fill="#4b5563")
        self.create_line(center_x, center_y - radius, center_x, center_y + radius, fill="#4b5563")
        knob_x = center_x + self.x * radius
        knob_y = center_y + self.y * radius
        knob_radius = max(10.0, radius * 0.17)
        self.create_oval(
            knob_x - knob_radius,
            knob_y - knob_radius,
            knob_x + knob_radius,
            knob_y + knob_radius,
            fill="#1677a8",
            outline="#73d5ff",
            width=2,
        )
        self.create_text(8, 10, anchor="nw", text=self.title, fill=TEXT, font=("Arial", 9))
