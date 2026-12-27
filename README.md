# FRC Virtual Controllers

This is a Python program with a Tkinter GUI. It creates two independent operating-system-visible virtual devices and operates them only through the program's mouse GUI:

1. `FRC Virtual Xbox Controller` — four axes, two analog triggers, and 14 digital buttons.
2. `FRC Virtual 10-Button Joystick` — exactly 10 digital buttons, no axes, and no POV hat.

## Project layout

Keep the Python files in one folder. No Python package folders or `__init__.py`
files are required:

```text
frc_virtual_controllers.py
app.py
controller_model.py
base.py
factory.py
linux_uinput.py
unsupported.py
windows_vjoy.py
windows_vxbox.py
main_window.py
widgets.py
README.md
WINDOWS_BACKEND.md
LICENSE
```

Run `frc_virtual_controllers.py` from this folder.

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

Install the required Windows virtual-device driver before running the program.
The program first attempts to use the vXbox/ScpVBus path for the Xbox-style
controller and uses vJoy for the 10-button joystick. If vXbox is not available,
it falls back to standard vJoy for both controllers. No additional Python
package is required.

## Windows vXbox/vJoy backend

For the preferred vXbox path, install the vXbox/ScpVBus virtual bus and make
the vXbox interface DLL available to the program. The vXbox project is a real
virtual Xbox-device interface, but its published installation notes describe
limited testing and Windows 7-era installation steps. The program detects it
when available and otherwise reports that it is using standard vJoy fallback.
The reference project and releases are available from the
[vXboxInterface repository](https://github.com/shauleiz/vXboxInterface).

Also configure one free vJoy device before starting the program:

- Generic joystick: exactly 10 buttons, no axes, and no POV hat.

If vXbox is not installed, configure two free vJoy devices:

- Xbox-style fallback: at least six axes and at least 14 buttons.
- Generic joystick: exactly 10 buttons, no axes, and no POV hat.

The status indicator reports whether the Xbox-style device is using vXbox or
standard vJoy. Driver Station/WPILib must still be tested on the target
computer because device mappings and port assignments are machine-specific.

## GUI-only input behavior

The program has no keyboard polling, keyboard shortcuts, global mouse hooks, physical-controller passthrough, or background input capture. Controller buttons are momentary mouse controls; they are active while a mouse button is held and release on mouse-up. Stick movement is proportional to click-drag position and returns to center on release. Trigger values are controlled by mouse-only sliders.

## FRC verification

The program can create the devices without a Driver Station or robot connection. Verify the actual FRC deployment separately on the target machine:

1. Start the program and confirm both status indicators say `Ready`.
2. In Driver Station, identify the two device names and assign their ports as needed. Do not assume a fixed port order.
3. Use WPILib `XboxController` for the Xbox-shaped device and `Joystick`/`GenericHID` for the ten-button device.
4. Confirm all buttons, trigger values, stick axes, simultaneous presses, and release behavior with a small diagnostic robot program.

An operating-system controller list alone is not sufficient to claim WPILib or Driver Station compatibility.
