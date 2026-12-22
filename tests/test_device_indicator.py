import pytest

from types import SimpleNamespace
from device_indicator import (
  get_device_indicator,
  GREEN,
  AMBER,
  RED,
  GRAY,
)

from device_indicator import BatteryWarning

def make_state(**kwargs):
  values = {
    "dongle_connected": True,
    "headset_on": "on",
    "battery_level": 3,
    "battery_status": "discharging",
  }

  values.update(kwargs)

  return SimpleNamespace(**values)


@pytest.mark.parametrize(
  ("dongle", "power", "status", "color"),
  [
    (False, None, "no_connection", RED),
    (False, "on", "no_connection", RED),
    (True, "off", "powered_off", GREEN),
    (True, None, "no_connection", GREEN),
  ],
)
def test_receiver_indicator(dongle, power, status, color):
  indicator = get_device_indicator(make_state(
    dongle_connected=dongle,
    headset_on=power,
    battery_level=0,
    battery_status="charging",
  ))

  assert indicator.status == status
  assert indicator.icon == "receiver"
  assert indicator.color == color
  assert indicator.battery_percent is None
  assert indicator.charging is False
  assert indicator.critical is False


@pytest.mark.parametrize(
  ("level", "color", "percentage", "critical"),
  [
    (4, GREEN, 100, False),
    (3, AMBER, 75, False),
    (2, AMBER, 50, False),
    (0, RED, None, True),
    (1, GRAY, None, False),
    (None, GRAY, None, False),
  ],
)
def test_battery_indicator(level, color, percentage, critical):
  indicator = get_device_indicator(make_state(
    battery_level=level,
  ))

  assert indicator.status == "powered_on"
  assert indicator.icon == "battery"
  assert indicator.color == color
  assert indicator.battery_percent == percentage
  assert indicator.critical is critical


@pytest.mark.parametrize(
  ("level", "color"),
  [
    (4, GREEN),
    (2, AMBER),
    (0, RED),
  ],
)
def test_charging_indicator(level, color):
  indicator = get_device_indicator(make_state(
    battery_level=level,
    battery_status="charging",
  ))

  assert indicator.color == color
  assert indicator.charging is True

@pytest.mark.parametrize(
  "steps",
  [
    [
      (3, False, False),
      (0, False, True),
      (0, False, False),
      (0, True, False),
      (2, False, False),
      (0, False, True),
    ],
    [
      (0, False, False),
      (0, True, True),
      (0, True, False),
    ],
    [
      (None, True, False),
      (0, False, True),
    ],
    [
      (None, False, False),
      (0, False, False),
      (0, True, True),
    ],
    [
      (0, True, True),
      (None, False, False),
      (1, False, False),
      (0, False, False),
    ],
  ],
  ids=[
    "critical_transition",
    "critical_on_activation",
    "battery_report_after_activation",
    "initial_critical_without_activation",
    "unknown_level_does_not_repeat",
  ],
)
def test_battery_warning(steps):
  warning = BatteryWarning()

  for level, activated, expected in steps:
    assert warning.update(
      make_state(battery_level=level),
      output_activated=activated,
    ) is expected


@pytest.mark.parametrize(
  "disconnected_state",
  [
    {"headset_on": "off"},
    {"dongle_connected": False},
    {"headset_on": None},
  ],
)
def test_battery_warning_resets_on_disconnect(
  disconnected_state,
):
  warning = BatteryWarning()

  assert warning.update(
    make_state(battery_level=0),
    output_activated=True,
  ) is True

  assert warning.update(make_state(
    battery_level=0,
    **disconnected_state,
  )) is False

  assert warning.update(
    make_state(battery_level=0),
  ) is False

  assert warning.update(
    make_state(battery_level=0),
    output_activated=True,
  ) is True

@pytest.mark.parametrize(
  ("level", "estimate", "expected"),
  [
    (4, 91.2, 91),
    (3, 68.4, 68),
    (2, 32.8, 33),
    (3, None, 75),
    (0, 25.0, None),
    (1, 68.0, None),
    (None, 68.0, None),
  ],
)
def test_estimated_battery_display(level, estimate, expected):
  indicator = get_device_indicator(make_state(
    battery_level=level,
    battery_estimated_percent=estimate,
  ))

  assert indicator.battery_percent == expected
  assert indicator.battery_level == (
    level if level in (0, 2, 3, 4) else None
  )
  assert indicator.critical is (level == 0)

def test_battery_estimate_rounding():
  first = get_device_indicator(make_state(
    battery_estimated_percent=68.2,
  ))

  second = get_device_indicator(make_state(
    battery_estimated_percent=68.1,
  ))

  assert first == second