# FRC Virtual Controllers

This is a Python program with a Tkinter GUI. It creates two independent operating-system-visible virtual devices and operates them only through the program's mouse GUI:

1. `FRC Virtual Xbox Controller` — four axes, two analog triggers, and 14 digital buttons.
2. `FRC Virtual 10-Button Joystick` — exactly 10 digital buttons, no axes, and no POV hat.

## Current backend support

### Linux

The Linux backend uses `/dev/uinput` directly and has no Python input-device dependency. It creates two separate evdev devices. At startup, the program checks whether the `uinput` kernel module and `/dev/uinput` are available. If they are not available, the device status displays the direct command needed to enable it.

A common manual setup is:

```bash
sudo modprobe uinput
sudo usermod -aG input "$USER"
```

Log out and back in after changing group membership. Confirm the device exists with `ls -l /dev/uinput`. A local udev rule may be required on distributions that do not grant the `input` group access.

Tkinter is normally included with Python on Windows. On Linux, install the
system Tkinter package if it is not already present. For Ubuntu/Debian:

```bash
sudo apt install python3-tk
python3 frc_virtual_controllers.py
```

For Arch-based distributions, including CachyOS:

```bash
sudo pacman -S tk
python3 frc_virtual_controllers.py
```

The same `frc_virtual_controllers.py` command is used on Windows and Linux.
The program detects the operating system at startup and selects the native
virtual-device backend automatically.

The Xbox-shaped Linux device uses standard gamepad evdev codes. This is appropriate for Linux applications, SDL, and software that reads evdev/joystick devices. It is not an XInput device; XInput is a Windows API.

### Windows

Install Python 3.10 or newer, then run the same entry file:

```powershell
py frc_virtual_controllers.py
```

The Python GUI will start on Windows, but real Windows virtual devices require
the signed native driver bridge described below.

## Windows native-device status

The repository includes a strict Windows backend boundary in `virtual_frc_controllers/backends/windows_vhf.py`, but it does not pretend that a normal HID device is XInput-compatible. Windows requires a signed kernel-mode virtual HID implementation for the claimed profiles. The Python program looks for an optional native module named `virtual_frc_windows_bridge` and reports a clear error when it is not installed.

The native bridge must expose:

```text
initialize()
update_xbox(xbox_state)
update_joystick(joystick_state)
release_all()
close()
```

That bridge is intentionally a separate deliverable because it must be developed, signed, installed, and tested as a Windows driver/bridge. ViGEmBus is not used.

## GUI-only input behavior

The program has no keyboard polling, keyboard shortcuts, global mouse hooks, physical-controller passthrough, or background input capture. Controller buttons are momentary mouse controls; they are active while a mouse button is held and release on mouse-up. Stick movement is proportional to click-drag position and returns to center on release. Trigger values are controlled by mouse-only sliders.

## FRC verification

The program can create the devices without a Driver Station or robot connection. Verify the actual FRC deployment separately on the target machine:

1. Start the program and confirm both status indicators say `Ready`.
2. In Driver Station, identify the two device names and assign their ports as needed. Do not assume a fixed port order.
3. Use WPILib `XboxController` for the Xbox-shaped device and `Joystick`/`GenericHID` for the ten-button device.
4. Confirm all buttons, trigger values, stick axes, simultaneous presses, and release behavior with a small diagnostic robot program.

An operating-system controller list alone is not sufficient to claim WPILib or Driver Station compatibility.
