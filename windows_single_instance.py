import ctypes
from ctypes import wintypes
from contextlib import contextmanager


MUTEX_NAME = r"Local\ArctisTray.SingleInstance"
ERROR_ALREADY_EXISTS = 183


@contextmanager
def single_instance(name=MUTEX_NAME):
  kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

  kernel32.CreateMutexW.argtypes = [
    wintypes.LPVOID,
    wintypes.BOOL,
    wintypes.LPCWSTR,
  ]
  kernel32.CreateMutexW.restype = wintypes.HANDLE

  kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
  kernel32.CloseHandle.restype = wintypes.BOOL

  ctypes.set_last_error(0)
  handle = kernel32.CreateMutexW(None, False, name)
  error = ctypes.get_last_error()

  if not handle:
    raise ctypes.WinError(error)

  if error == ERROR_ALREADY_EXISTS:
    if not kernel32.CloseHandle(handle):
      raise ctypes.WinError(ctypes.get_last_error())
    yield False
    return

  try:
    yield True
  finally:
    if not kernel32.CloseHandle(handle):
      raise ctypes.WinError(ctypes.get_last_error())