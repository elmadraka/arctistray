import pytest
import windows_startup as startup

from unittest.mock import MagicMock


EXECUTABLE = r"C:\My Apps\ArctisTray-beta.exe"
COMMAND = f'"{EXECUTABLE}" --startup'


@pytest.fixture
def registry(monkeypatch):
  fake = MagicMock()

  for name in (
    "HKEY_CURRENT_USER",
    "KEY_QUERY_VALUE",
    "KEY_SET_VALUE",
    "REG_SZ",
  ):
    setattr(fake, name, getattr(startup.winreg, name))

  monkeypatch.setattr(startup, "winreg", fake)
  monkeypatch.setattr(startup.sys, "frozen", True, raising=False)
  monkeypatch.setattr(startup.sys, "executable", EXECUTABLE)

  return fake


def test_source_startup_not_supported(monkeypatch, registry):
  monkeypatch.setattr(startup.sys, "frozen", False)

  assert startup.is_startup_supported() is False
  assert startup.is_startup_enabled() is False

  with pytest.raises(OSError):
    startup.set_startup_enabled(True)

  with pytest.raises(OSError):
    startup.set_startup_enabled(False)

  assert registry.mock_calls == []


def test_enable_startup(registry):
  assert startup.is_startup_supported() is True

  startup.set_startup_enabled(True)

  registry.CreateKeyEx.assert_called_once_with(
    registry.HKEY_CURRENT_USER,
    startup.RUN_KEY,
    0,
    registry.KEY_SET_VALUE,
  )

  key = registry.CreateKeyEx.return_value.__enter__.return_value

  registry.SetValueEx.assert_called_once_with(
    key,
    startup.VALUE_NAME,
    0,
    registry.REG_SZ,
    COMMAND,
  )


@pytest.mark.parametrize(
  ("command", "valid_type", "expected"),
  [
    (COMMAND, True, True),
    (r'"D:\Old\ArctisTray.exe" --startup', True, False),
    (f'"{EXECUTABLE}"', True, False),
    (COMMAND, False, False),
  ],
)
def test_startup_registration(
  registry,
  command,
  valid_type,
  expected,
):
  registry.QueryValueEx.return_value = (
    command,
    registry.REG_SZ if valid_type else 999,
  )

  assert startup.is_startup_enabled() is expected


@pytest.mark.parametrize(
  "operation",
  ["OpenKey", "QueryValueEx"],
)
def test_missing_startup_registration(registry, operation):
  getattr(registry, operation).side_effect = FileNotFoundError

  assert startup.is_startup_enabled() is False


def test_disable_startup(registry):
  startup.set_startup_enabled(False)

  registry.OpenKey.assert_called_once_with(
    registry.HKEY_CURRENT_USER,
    startup.RUN_KEY,
    0,
    registry.KEY_SET_VALUE,
  )

  key = registry.OpenKey.return_value.__enter__.return_value

  registry.DeleteValue.assert_called_once_with(
    key,
    startup.VALUE_NAME,
  )


@pytest.mark.parametrize(
  "operation",
  ["OpenKey", "DeleteValue"],
)
def test_disable_missing_startup_registration(registry, operation):
  getattr(registry, operation).side_effect = FileNotFoundError

  startup.set_startup_enabled(False)


def test_read_permission_error(registry):
  registry.OpenKey.side_effect = PermissionError

  with pytest.raises(PermissionError):
    startup.is_startup_enabled()


def test_write_permission_error(registry):
  registry.CreateKeyEx.side_effect = PermissionError

  with pytest.raises(PermissionError):
    startup.set_startup_enabled(True)


def test_startup_command_too_long(monkeypatch, registry):
  monkeypatch.setattr(
    startup.sys,
    "executable",
    "C:\\" + "x" * 260 + ".exe",
  )

  with pytest.raises(OSError):
    startup.set_startup_enabled(True)

  registry.CreateKeyEx.assert_not_called()