import pytest

from battery_estimator import BatteryEstimator
from types import SimpleNamespace

@pytest.mark.parametrize(
  ("saved_percent", "level", "expected"),
  [
    (60, 3, 60),
    (68, 3, 68),
    (68, 2, 50),
    (42, 3, 75),
    (68, 4, 100),
    (50, 3, 50),
    (None, 2, 50),
    (35, 2, 35),
  ],
)
def test_reconciles_estimated_percentage(
  saved_percent,
  level,
  expected,
):
  estimator = BatteryEstimator(
    30,
    saved_percent,
  )

  assert estimator.observe(level) == expected


def test_estimates_discharge():
  estimator = BatteryEstimator(30)

  estimator.observe(3)

  assert estimator.advance(3 * 3600) == pytest.approx(65)


def test_repeated_reading_preserves_estimate():
  estimator = BatteryEstimator(30)

  estimator.observe(3)
  estimator.advance(3 * 3600)

  assert estimator.observe(3) == pytest.approx(65)


def test_does_not_exceed_confirmed_range():
  estimator = BatteryEstimator(30)

  estimator.observe(3)

  assert estimator.advance(12 * 3600) == 50


def test_does_not_discharge_without_confirmed_level():
  estimator = BatteryEstimator(30, 60)

  assert estimator.advance(3600) == 60


def test_critical_battery_clears_estimate():
  estimator = BatteryEstimator(30, 35)

  assert estimator.observe(0) is None


def test_calibrates_autonomy():
  estimator = BatteryEstimator(30)

  assert estimator.calibrate(3, 2, 6 * 3600)

  assert estimator.autonomy_hours == pytest.approx(28.5)


def test_does_not_calibrate_unknown_critical_threshold():
  estimator = BatteryEstimator(30)

  assert not estimator.calibrate(2, 0, 6 * 3600)

  assert estimator.autonomy_hours == 30

def update(
  estimator,
  now,
  level=3,
  *,
  power="on",
  status="discharging",
  usb=False,
  connected=True,
  fresh=True,
):
  state = SimpleNamespace(
    dongle_connected=connected,
    headset_on=power,
    battery_status=status,
    battery_level=level,
    usb_connected=usb,
  )

  return estimator.update(
    state,
    now=now,
    confirmed_level=level if fresh else None,
  )


def test_does_not_advance_from_cached_readings():
  estimator = BatteryEstimator(30, 60)

  update(estimator, 0)
  update(estimator, 5, fresh=False)

  assert estimator.estimated_percent == 60

  update(estimator, 10)

  assert estimator.estimated_percent == pytest.approx(
    60 - 10 / 1080
  )


def test_pauses_and_resumes_estimation():
  estimator = BatteryEstimator(30, 60)

  update(estimator, 0)

  update(
    estimator,
    20,
    power="off",
    status=None,
    fresh=False,
  )

  saved = estimator.estimated_percent

  update(estimator, 1000, fresh=False)
  update(estimator, 1002)

  assert estimator.estimated_percent == saved

  update(estimator, 1012)

  assert estimator.estimated_percent == pytest.approx(
    60 - 30 / 1080
  )


def test_ignores_long_gap_between_readings():
  estimator = BatteryEstimator(30, 60)

  update(estimator, 0)
  update(estimator, 1000)

  assert estimator.estimated_percent == 60


def test_partial_interval_does_not_calibrate():
  estimator = BatteryEstimator(30)

  update(estimator, 0, 3)
  update(estimator, 10, 2)

  assert estimator.autonomy_hours == 30


def test_calibrates_after_confirmed_full_charge():
  estimator = BatteryEstimator(30)

  update(
    estimator,
    0,
    4,
    status="fully_charged",
    usb=True,
  )

  assert estimator.estimated_percent == 100

  update(estimator, 10, 4)

  for now in range(20, 21610, 10):
    update(estimator, now, 4)

  update(estimator, 21610, 3)

  assert estimator.autonomy_hours == pytest.approx(28.5)


def test_preserves_estimate_on_disconnect():
  estimator = BatteryEstimator(30, 60)

  update(estimator, 0)

  update(
    estimator,
    10,
    connected=False,
    fresh=False,
  )

  saved = estimator.estimated_percent

  update(estimator, 1000)

  assert estimator.estimated_percent == saved