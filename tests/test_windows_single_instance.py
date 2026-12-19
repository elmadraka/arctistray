import sys
import uuid
import pytest

from windows_single_instance import single_instance


pytestmark = pytest.mark.skipif(
  sys.platform != "win32",
  reason="Requires Windows",
)


@pytest.fixture
def mutex_name():
  return rf"Local\ArctisTray.Test.{uuid.uuid4()}"


def test_prevents_duplicate_instance(mutex_name):
  with single_instance(mutex_name) as acquired:
    assert acquired is True

    with single_instance(mutex_name) as duplicate:
      assert duplicate is False

    with single_instance(mutex_name) as duplicate:
      assert duplicate is False

  with single_instance(mutex_name) as acquired:
    assert acquired is True


def test_releases_mutex_on_exception(mutex_name):
  with pytest.raises(RuntimeError):
    with single_instance(mutex_name) as acquired:
      assert acquired is True
      raise RuntimeError("Simulated failure")

  with single_instance(mutex_name) as acquired:
    assert acquired is True