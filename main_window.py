"""Tkinter window for the two mouse-operated virtual FRC controllers."""

from __future__ import annotations

import tkinter as tk
from dataclasses import dataclass

from ..backends.base import ControllerBackend, DeviceStatus
from ..controller_model import JoystickState, XboxState, apply_radial_deadzone
from .widgets import BG, PANEL, TEXT, MomentaryButton, MouseOnlySlider, StickWidget


@dataclass
class _ButtonBinding:
    widget: MomentaryButton
    name: str


class MainWindow:
    def __init__(self, root: tk.Tk, backend: ControllerBackend) -> None:
        self.root = root
        self.backend = backend
        self.xbox = XboxState()
        self.joystick = JoystickState()
        self._xbox_buttons: list[_ButtonBinding] = []
        self._joystick_buttons: list[tuple[MomentaryButton, int]] = []

        self.root.title("FRC Virtual Controllers")
        self.root.configure(bg=BG)
        self.root.minsize(900, 590)
        self.root.geometry("1120x700")
        self._build_ui()
        self._set_initial_status()
        self._send_all_states()

    def _frame(self, parent: tk.Misc, **kwargs) -> tk.Frame:
        return tk.Frame(parent, bg=BG, **kwargs)

    def _label_frame(self, parent: tk.Misc, text: str, **kwargs) -> tk.LabelFrame:
        return tk.LabelFrame(
            parent,
            text=text,
            bg=PANEL,
            fg="#9cc9ff",
            activebackground=PANEL,
            activeforeground="#9cc9ff",
            bd=1,
            relief="groove",
            padx=6,
            pady=6,
            font=("Arial", 10, "bold"),
            **kwargs,
        )

    def _text_label(self, parent: tk.Misc, text: str = "", **kwargs) -> tk.Label:
        return tk.Label(parent, text=text, bg=PANEL, fg=TEXT, **kwargs)

    def _build_ui(self) -> None:
        outer = self._frame(self.root)
        outer.pack(fill="both", expand=True, padx=10, pady=10)

        header = self._frame(outer)
        header.pack(fill="x", pady=(0, 8))
        tk.Label(
            header,
            text="FRC Virtual Controllers",
            bg=BG,
            fg="#ffffff",
            font=("Arial", 16, "bold"),
        ).pack(side="left")
        tk.Button(
            header,
            text="Release All",
            command=self.release_all,
            takefocus=0,
            bg="#303844",
            fg=TEXT,
            activebackground="#3b4654",
            activeforeground=TEXT,
            relief="flat",
            padx=10,
            pady=5,
        ).pack(side="right")

        devices = self._frame(outer)
        devices.pack(fill="both", expand=True)
        self._build_xbox_panel(devices).pack(side="left", fill="both", expand=True, padx=(0, 5))
        self._build_joystick_panel(devices).pack(side="right", fill="y", padx=(5, 0))

        settings = self._label_frame(outer, "Analog settings")
        settings.pack(fill="x", pady=(8, 0))
        tk.Label(settings, text="Radial deadzone", bg=PANEL, fg=TEXT).pack(side="left")
        self.deadzone_slider = MouseOnlySlider(
            settings, 0, 50, 10, lambda value: self._settings_changed(), width=180
        )
        self.deadzone_slider.pack(side="left", padx=(8, 4))
        self.deadzone_value = tk.Label(settings, text="10%", bg=PANEL, fg=TEXT, width=5)
        self.deadzone_value.pack(side="left")
        tk.Label(settings, text="Stick sensitivity", bg=PANEL, fg=TEXT).pack(side="left", padx=(20, 0))
        self.sensitivity_slider = MouseOnlySlider(
            settings, 25, 200, 100, lambda value: self._settings_changed(), width=180
        )
        self.sensitivity_slider.pack(side="left", padx=(8, 4))
        self.sensitivity_value = tk.Label(settings, text="100%", bg=PANEL, fg=TEXT, width=6)
        self.sensitivity_value.pack(side="left")

    def _build_xbox_panel(self, parent: tk.Misc) -> tk.LabelFrame:
        panel = self._label_frame(parent, "Xbox-compatible controller")
        self.xbox_status = self._text_label(panel, anchor="w", justify="left", wraplength=720)
        self.xbox_status.pack(fill="x", pady=(0, 4))

        controls = self._frame(panel)
        controls.pack(fill="both", expand=True)
        controls.grid_columnconfigure(1, weight=1)

        left_column = self._frame(controls)
        left_column.grid(row=0, column=0, sticky="n", padx=4)
        self._add_xbox_button(left_column, "LB", "LB").pack(pady=2)
        self.left_stick = StickWidget(left_column, "Left stick", lambda x, y: self._stick_changed("left", x, y))
        self.left_stick.pack(pady=4)
        self._add_xbox_button(left_column, "LS", "LS").pack(pady=2)

        middle_column = self._frame(controls)
        middle_column.grid(row=0, column=1, sticky="nsew", padx=4)
        middle_controls = self._frame(middle_column)
        middle_controls.pack(pady=30)
        dpad = self._frame(middle_controls)
        dpad.grid(row=0, column=0, padx=5)
        self._add_xbox_button(dpad, "DPad Up", "▲").grid(row=0, column=1, padx=2, pady=2)
        self._add_xbox_button(dpad, "DPad Left", "◀").grid(row=1, column=0, padx=2, pady=2)
        self._add_xbox_button(dpad, "DPad Right", "▶").grid(row=1, column=2, padx=2, pady=2)
        self._add_xbox_button(dpad, "DPad Down", "▼").grid(row=2, column=1, padx=2, pady=2)

        face = self._frame(middle_controls)
        face.grid(row=0, column=1, padx=5)
        self._add_xbox_button(face, "Y", "Y").grid(row=0, column=1, padx=2, pady=2)
        self._add_xbox_button(face, "X", "X").grid(row=1, column=0, padx=2, pady=2)
        self._add_xbox_button(face, "B", "B").grid(row=1, column=2, padx=2, pady=2)
        self._add_xbox_button(face, "A", "A").grid(row=2, column=1, padx=2, pady=2)

        utility = self._frame(middle_column)
        utility.pack()
        self._add_xbox_button(utility, "View", "View").pack(side="left", padx=3)
        self._add_xbox_button(utility, "Menu", "Menu").pack(side="left", padx=3)

        right_column = self._frame(controls)
        right_column.grid(row=0, column=2, sticky="n", padx=4)
        self._add_xbox_button(right_column, "RB", "RB").pack(pady=2)
        self.right_stick = StickWidget(right_column, "Right stick", lambda x, y: self._stick_changed("right", x, y))
        self.right_stick.pack(pady=4)
        self._add_xbox_button(right_column, "RS", "RS").pack(pady=2)

        triggers = self._frame(panel)
        triggers.pack(fill="x", pady=(4, 0))
        self.left_trigger = self._add_trigger(triggers, "LT", "left_trigger")
        self.right_trigger = self._add_trigger(triggers, "RT", "right_trigger")

        self.xbox_diagnostics = self._text_label(panel, anchor="w", justify="left", wraplength=720)
        self.xbox_diagnostics.pack(fill="x", pady=(5, 0))
        return panel

    def _build_joystick_panel(self, parent: tk.Misc) -> tk.LabelFrame:
        panel = self._label_frame(parent, "Generic joystick — 10 buttons", width=245)
        panel.pack_propagate(False)
        panel.configure(width=245)
        self.joystick_status = self._text_label(panel, anchor="w", justify="left", wraplength=220)
        self.joystick_status.pack(fill="x", pady=(0, 8))
        grid = self._frame(panel)
        grid.pack()
        for index in range(1, 11):
            button = MomentaryButton(
                grid,
                str(index),
                lambda pressed, number=index: self._joystick_button_changed(number, pressed),
                width=65,
                height=48,
            )
            row = (index - 1) // 3
            column = (index - 1) % 3
            button.grid(row=row, column=column, padx=2, pady=2)
            self._joystick_buttons.append((button, index))
        self.joystick_diagnostics = self._text_label(panel, anchor="w", justify="left", wraplength=220)
        self.joystick_diagnostics.pack(fill="x", pady=(12, 0))
        return panel

    def _add_xbox_button(self, parent: tk.Misc, name: str, label: str) -> MomentaryButton:
        button = MomentaryButton(
            parent,
            label,
            lambda pressed, button_name=name: self._xbox_button_changed(button_name, pressed),
        )
        self._xbox_buttons.append(_ButtonBinding(button, name))
        return button

    def _add_trigger(self, parent: tk.Misc, label: str, state_name: str) -> MouseOnlySlider:
        frame = self._frame(parent)
        frame.pack(side="left", fill="x", expand=True, padx=6)
        tk.Label(frame, text=label, bg=BG, fg=TEXT).pack()
        slider = MouseOnlySlider(
            frame,
            0,
            1000,
            0,
            lambda value, name=state_name: self._trigger_changed(name, value),
            width=210,
        )
        slider.pack(fill="x")
        return slider

    def _set_initial_status(self) -> None:
        xbox, joystick = self.backend.statuses()
        self._apply_status(self.xbox_status, xbox)
        self._apply_status(self.joystick_status, joystick)

    @staticmethod
    def _apply_status(label: tk.Label, status: DeviceStatus) -> None:
        if status.created:
            label.configure(text=f"● Ready — {status.message}", fg="#89e6a8")
        else:
            detail = f" — {status.error}" if status.error else ""
            label.configure(text=f"● Unavailable — {status.message}{detail}", fg="#ffb4ab")

    def _settings_changed(self) -> None:
        self.deadzone_value.configure(text=f"{self.deadzone_slider.value:.0f}%")
        self.sensitivity_value.configure(text=f"{self.sensitivity_slider.value:.0f}%")
        for name, widget in (("left", self.left_stick), ("right", self.right_stick)):
            self._stick_changed(name, widget.x, widget.y)

    def _stick_changed(self, which: str, x: float, y: float) -> None:
        output_x, output_y = apply_radial_deadzone(
            x,
            y,
            self.deadzone_slider.value / 100.0,
            self.sensitivity_slider.value / 100.0,
        )
        if which == "left":
            self.xbox.left_x, self.xbox.left_y = output_x, output_y
        else:
            self.xbox.right_x, self.xbox.right_y = output_x, output_y
        self._send_xbox()
        self._update_diagnostics()

    def _trigger_changed(self, name: str, value: float) -> None:
        setattr(self.xbox, name, float(value) / 1000.0)
        self._send_xbox()
        self._update_diagnostics()

    def _xbox_button_changed(self, name: str, pressed: bool) -> None:
        self.xbox.set_button(name, pressed)
        self._send_xbox()
        self._update_diagnostics()

    def _joystick_button_changed(self, number: int, pressed: bool) -> None:
        self.joystick.set_button(number, pressed)
        self._send_joystick()
        self._update_diagnostics()

    def _send_xbox(self) -> None:
        try:
            self.backend.update_xbox(self.xbox)
        except Exception as exc:
            self.xbox_status.configure(text=f"● Backend error — {type(exc).__name__}: {exc}", fg="#ffb4ab")

    def _send_joystick(self) -> None:
        try:
            self.backend.update_joystick(self.joystick)
        except Exception as exc:
            self.joystick_status.configure(text=f"● Backend error — {type(exc).__name__}: {exc}", fg="#ffb4ab")

    def _send_all_states(self) -> None:
        self._send_xbox()
        self._send_joystick()
        self._update_diagnostics()

    def _update_diagnostics(self) -> None:
        self.xbox_diagnostics.configure(
            text=(
                "Axes: "
                f"LX {self.xbox.left_x:+.2f}  LY {self.xbox.left_y:+.2f}   "
                f"RX {self.xbox.right_x:+.2f}  RY {self.xbox.right_y:+.2f}\n"
                f"Triggers: LT {self.xbox.left_trigger:.0%}  RT {self.xbox.right_trigger:.0%}\n"
                f"Buttons down: {', '.join(sorted(self.xbox.buttons)) or 'none'}"
            )
        )
        pressed = ", ".join(str(number) for number in sorted(self.joystick.buttons)) or "none"
        self.joystick_diagnostics.configure(text=f"Buttons down: {pressed}")

    def release_all(self) -> None:
        self.xbox.neutralize()
        self.joystick.neutralize()
        for binding in self._xbox_buttons:
            binding.widget.force_release()
        for button, _ in self._joystick_buttons:
            button.force_release()
        self.left_stick.set_position(0.0, 0.0, notify=False)
        self.right_stick.set_position(0.0, 0.0, notify=False)
        self.left_trigger.set(0, notify=False)
        self.right_trigger.set(0, notify=False)
        try:
            self.backend.release_all()
        finally:
            self._update_diagnostics()

    def close(self) -> None:
        try:
            self.release_all()
            self.backend.close()
        finally:
            self.root.destroy()
