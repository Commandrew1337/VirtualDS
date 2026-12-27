from virtual_frc_controllers.controller_model import (
    JOYSTICK_BUTTONS,
    XBOX_BUTTONS,
    JoystickState,
    XboxState,
    apply_radial_deadzone,
)


def test_required_button_counts_and_names() -> None:
    assert len(XBOX_BUTTONS) == 14
    assert len(JOYSTICK_BUTTONS) == 10
    assert JOYSTICK_BUTTONS[-1] == "10"


def test_radial_deadzone_centers_small_diagonal_input() -> None:
    assert apply_radial_deadzone(0.05, 0.05, 0.10, 1.0) == (0.0, 0.0)


def test_radial_deadzone_preserves_direction() -> None:
    x, y = apply_radial_deadzone(0.5, 0.5, 0.1, 1.0)
    assert x > 0 and y > 0
    assert abs(x - y) < 1e-12


def test_states_support_simultaneous_buttons_and_neutralize() -> None:
    xbox = XboxState()
    xbox.set_button("A", True)
    xbox.set_button("LB", True)
    assert xbox.buttons == {"A", "LB"}
    joystick = JoystickState()
    joystick.set_button(1, True)
    joystick.set_button(10, True)
    assert joystick.buttons == {1, 10}
    xbox.neutralize()
    joystick.neutralize()
    assert not xbox.buttons and not joystick.buttons
