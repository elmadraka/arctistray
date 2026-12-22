import math


class BatteryEstimator:
  RANGES = {
    4: (75.0, 100.0),
    3: (50.0, 75.0),
    2: (1.0, 50.0),
  }

  CALIBRATION_WEIGHT = 0.25

  def __init__(
    self,
    autonomy_hours,
    estimated_percent=None,
  ):
    if (
      not math.isfinite(autonomy_hours)
      or autonomy_hours <= 0
    ):
      raise ValueError(
        "Battery autonomy must be positive and finite"
      )

    self.autonomy_hours = float(autonomy_hours)

    self.estimated_percent = (
      estimated_percent
      if (
        estimated_percent is not None
        and math.isfinite(estimated_percent)
        and 1 <= estimated_percent <= 100
      )
      else None
    )

    self._level = None
    self._active_at = None
    self._reset_calibration()

  def observe(self, level):
    limits = self.RANGES.get(level)
    self._level = level if limits is not None else None

    if level == 0:
      self.estimated_percent = None

    elif limits is not None:
      lower, upper = limits

      if (
        self.estimated_percent is None
        or not lower <= self.estimated_percent <= upper
      ):
        self.estimated_percent = upper

    return self.estimated_percent

  def advance(self, seconds):
    if not math.isfinite(seconds) or seconds < 0:
      raise ValueError(
        "Elapsed time must be finite and non-negative"
      )

    if (
      self._level is None
      or self.estimated_percent is None
    ):
      return self.estimated_percent

    lower, _ = self.RANGES[self._level]

    consumed = (
      100 * seconds
      / (self.autonomy_hours * 3600)
    )

    self.estimated_percent = max(
      lower,
      self.estimated_percent - consumed,
    )

    return self.estimated_percent

  def calibrate(self, start_level, end_level, seconds):
    if (
      (start_level, end_level) not in ((4, 3), (3, 2))
      or not math.isfinite(seconds)
      or seconds <= 0
    ):
      return False

    observed_hours = seconds / 900

    self.autonomy_hours += self.CALIBRATION_WEIGHT * (
      observed_hours - self.autonomy_hours
    )

    return True

  def _reset_calibration(self, level=None):
    self._calibration_level = level
    self._calibration_seconds = 0.0

  def _finish_interval(self, now, max_gap_seconds):
    if self._active_at is None:
      return False

    seconds = now - self._active_at
    self._active_at = None

    if not 0 <= seconds <= max_gap_seconds:
      self._reset_calibration()
      return False

    self.advance(seconds)

    if self._calibration_level is not None:
      self._calibration_seconds += seconds

    return True

  def update(
    self,
    state,
    *,
    now,
    confirmed_level=None,
    max_gap_seconds=30.0,
  ):
    running = (
      state.dongle_connected
      and state.headset_on == "on"
      and not state.usb_connected
      and state.battery_status == "discharging"
    )

    if running and confirmed_level is None:
      return self.estimated_percent

    continuous = self._finish_interval(
      now,
      max_gap_seconds,
    )

    if not state.dongle_connected:
      self.observe(None)
      self._reset_calibration()
      return self.estimated_percent

    if (
      state.battery_status == "fully_charged"
      and state.battery_level == 4
    ):
      self.observe(4)
      self.estimated_percent = 100.0
      self._reset_calibration(4)
      return self.estimated_percent

    if (
      state.usb_connected
      or state.battery_status in (
        "charging",
        "fully_charged",
      )
    ):
      self._reset_calibration()

      if confirmed_level is not None:
        self.observe(confirmed_level)

      return self.estimated_percent

    if not running:
      if state.headset_on != "off":
        self._reset_calibration()
        self.observe(None)

      elif (
        confirmed_level is not None
        and confirmed_level != self._level
      ):
        self._reset_calibration()
        self.observe(confirmed_level)

      return self.estimated_percent

    previous_level = self._level

    if confirmed_level != previous_level:
      if (
        continuous
        and previous_level == self._calibration_level
      ):
        self.calibrate(
          previous_level,
          confirmed_level,
          self._calibration_seconds,
        )

      anchor = (
        confirmed_level
        if (
          continuous
          and (previous_level, confirmed_level) in (
            (4, 3),
            (3, 2),
          )
        )
        else None
      )

      self._reset_calibration(anchor)

    self.observe(confirmed_level)

    if self._level is not None:
      self._active_at = now
    else:
      self._reset_calibration()

    return self.estimated_percent