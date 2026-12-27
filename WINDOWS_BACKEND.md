# Windows native backend contract

The GUI is deliberately separated from the Windows implementation. A signed native bridge must create and own both virtual devices. The bridge is responsible for the Windows-specific requirements that Python cannot safely provide by itself:

- Xbox-compatible/XInput behavior, if that compatibility is claimed.
- A separate generic joystick with exactly 10 buttons and no axes.
- Driver installation and cleanup.
- Translation of the state objects into native input reports.

The Python module `virtual_frc_windows_bridge` is loaded at startup and must provide:

```python
def initialize() -> None: ...
def update_xbox(state) -> None: ...
def update_joystick(state) -> None: ...
def release_all() -> None: ...
def close() -> None: ...
```

The bridge should reject initialization if the required signed driver is absent. Do not replace it with a keyboard emulator or ordinary HID device while retaining an XInput compatibility claim.
