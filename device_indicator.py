from dataclasses import dataclass


GREEN = "#63b88a"
AMBER = "#e5a84c"
RED = "#df6666"
GRAY = "#96999d"


@dataclass(frozen=True, slots=True)
class DeviceIndicator:
  status: str
  icon: str
  color: str
  battery_level: int | None = None
  charging: bool = False

  @property
  def battery_percent(self):
    if self.battery_level in (2, 3, 4):
      return self.battery_level * 25

    return None

  @property
  def critical(self):
    return self.battery_level == 0


def get_device_indicator(state):
  if not state.dongle_connected or state.headset_on != "on":
    status = (
      "powered_off"
      if state.dongle_connected and state.headset_on == "off"
      else "no_connection"
    )

    return DeviceIndicator(
      status=status,
      icon="receiver",
      color=GREEN if state.dongle_connected else RED,
    )

  colors = {
    0: RED,
    2: AMBER,
    3: AMBER,
    4: GREEN,
  }

  level = state.battery_level

  if level not in colors:
    level = None

  return DeviceIndicator(
    status="powered_on",
    icon="battery",
    color=colors.get(level, GRAY),
    battery_level=level,
    charging=state.battery_status == "charging",
  )

class BatteryWarning:
  def __init__(self):
    self._reset()

  def _reset(self):
    self._previous_level = None
    self._output_activated = False
    self._notified = False

  def update(self, state, *, output_activated=False):
    if not state.dongle_connected or state.headset_on != "on":
      self._reset()
      return False

    if output_activated:
      self._output_activated = True

    level = state.battery_level

    if level not in (0, 2, 3, 4):
      return False

    previous = self._previous_level
    self._previous_level = level

    if level != 0:
      self._notified = False
      return False

    if self._notified:
      return False

    if (
      self._output_activated
      or (previous is not None and previous != 0)
    ):
      self._notified = True
      return True

    return False