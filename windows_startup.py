import sys
import winreg


RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE_NAME = "ArctisTray"


def is_startup_supported():
  return bool(getattr(sys, "frozen", False))


def _startup_command():
  return f'"{sys.executable}" --startup'


def is_startup_enabled():
  if not is_startup_supported():
    return False

  try:
    with winreg.OpenKey(
      winreg.HKEY_CURRENT_USER,
      RUN_KEY,
      0,
      winreg.KEY_QUERY_VALUE,
    ) as key:
      value, value_type = winreg.QueryValueEx(key, VALUE_NAME)
  except FileNotFoundError:
    return False

  return (
    value_type == winreg.REG_SZ
    and value == _startup_command()
  )


def set_startup_enabled(enabled):
  if not is_startup_supported():
    raise OSError("Startup registration requires a compiled executable.")

  if enabled:
    command = _startup_command()

    if len(command.encode("utf-16-le")) // 2 > 260:
      raise OSError("Startup command exceeds the Windows length limit.")

    with winreg.CreateKeyEx(
      winreg.HKEY_CURRENT_USER,
      RUN_KEY,
      0,
      winreg.KEY_SET_VALUE,
    ) as key:
      winreg.SetValueEx(
        key,
        VALUE_NAME,
        0,
        winreg.REG_SZ,
        command,
      )
    return

  try:
    with winreg.OpenKey(
      winreg.HKEY_CURRENT_USER,
      RUN_KEY,
      0,
      winreg.KEY_SET_VALUE,
    ) as key:
      winreg.DeleteValue(key, VALUE_NAME)
  except FileNotFoundError:
    pass