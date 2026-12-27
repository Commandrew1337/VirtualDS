# Windows vXbox/vJoy backend

The Windows implementation first looks for the legacy vXbox/vGen virtual-bus
path. When it is installed and running, the first controller is created as a
virtual Xbox controller. The second controller uses the separately installed
vJoy driver. Both interfaces are called through Python's standard `ctypes`
library; no Python input package or `virtual_frc_windows_bridge` module is
required.

The vXbox path is real, but it is an older ScpVBus/vXboxInterface project. Its
published installation notes describe limited testing and Windows 7-era
installation steps. The program therefore detects it when available and falls
back to standard vJoy when it is not available. The fallback remains useful
for FRC because the Driver Station can recognize Windows joysticks.

Install and configure vJoy before running the program. The program searches
free vJoy devices by their capabilities rather than assuming that Driver
Station port numbers match vJoy device IDs.

For the preferred vXbox path, install the vXbox/ScpVBus virtual bus and make
the vXbox interface DLL available to the program. The program will select a
free vXbox slot automatically.

The reference project and its release downloads are available at the
[vXboxInterface repository](https://github.com/shauleiz/vXboxInterface). Its
published notes identify this as a legacy path: limited testing, Windows
7-era installation instructions, and possible vJoy cohabitation issues. Use
the vJoy fallback if the vXbox driver is not suitable for the target Windows
installation.

Also configure one free vJoy device:

- Generic joystick: exactly 10 buttons, no axes, and no POV hat.

If the vXbox components are not installed, configure two free vJoy devices as
the fallback:

- Xbox-style fallback: at least six axes and at least 14 buttons. The six axes
  are X, Y, Z, Rx, Ry, and Rz.
- Generic joystick: exactly 10 buttons, no axes, and no POV hat.

When vXbox is active, the status indicator identifies the vXbox slot. When the
fallback is active, it explicitly identifies standard vJoy/DirectInput.
