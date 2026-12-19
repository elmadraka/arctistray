import argparse
import queue
import signal
import sys

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QSystemTrayIcon

from arctis_device import ArctisDevice
from audio_controller import AudioController
from tray_ui import TrayController, show_already_running
from windows_single_instance import single_instance

import logging
from pathlib import Path

logger = logging.getLogger(__name__)


def configure_logging(debug):
  if not debug:
    return

  if getattr(sys, "frozen", False):
    executable = Path(sys.executable)
    log_path = executable.with_name(f"{executable.stem}_log.log")
  else:
    log_path = Path(__file__).resolve().with_name("ArctisTray_log.log")

  logging.basicConfig(
    filename=log_path,
    filemode="w",
    encoding="utf-8",
    level=logging.DEBUG,
    format="%(asctime)s [%(levelname)s] [%(threadName)s] %(name)s: %(message)s",
    force=True,
  )

  logger.info("ArctisTray debug mode started.")

def main():
  parser = argparse.ArgumentParser()
  parser.add_argument(
    "--debug",
    action="store_true",
    help="Enable debug interface options",
  )
  parser.add_argument(
    "--startup",
    action="store_true",
    help="Start silently with Windows",
  )
  args, qt_args = parser.parse_known_args()

  with single_instance() as acquired:
    if not acquired:
      if not args.startup:
        app = QApplication([sys.argv[0], *qt_args])
        app.setApplicationName("ArctisTray")
        show_already_running()
      return 0

    configure_logging(args.debug)

    try:
      return run_application(args, qt_args)
    except Exception:
      if args.debug:
        logger.exception("ArctisTray terminated unexpectedly.")
      raise

def run_application(args, qt_args):
  app = QApplication([sys.argv[0], *qt_args])
  app.setApplicationName("ArctisTray")
  app.setQuitOnLastWindowClosed(False)

  if not QSystemTrayIcon.isSystemTrayAvailable():
    logger.error("System tray is not available.")
    return 1

  controller = TrayController(
    app,
    debug=args.debug,
    show_panel=args.debug and not args.startup,
  )

  pending_events = queue.Queue()

  def on_device_event(event):
    pending_events.put(event)

  device = ArctisDevice(
    "arctis_7_plus.yml",
    on_event=on_device_event,
  )
  
  audio_controller = AudioController(device)

  try:
    audio_controller.start()
  except Exception:
    audio_controller.stop()
    device.stop()
    raise

  controller.panel.update_device_state(
    device.name,
    device.state,
  )

  def refresh_device_state():
    changed = False

    while True:
      try:
        pending_events.get_nowait()
        changed = True
      except queue.Empty:
        break

    if changed:
      controller.panel.update_device_state(
        device.name,
        device.state,
      )

  update_timer = QTimer(app)
  update_timer.timeout.connect(refresh_device_state)
  update_timer.start(50)

  def stop_components():
    audio_controller.stop()
    device.stop()

  app.aboutToQuit.connect(stop_components)

  interrupt_requested = [False]

  def handle_sigint(_signum, _frame):
    interrupt_requested[0] = True

  previous_handler = signal.signal(
    signal.SIGINT,
    handle_sigint,
  )

  interrupt_timer = QTimer()
  interrupt_timer.timeout.connect(
    lambda: app.quit()
    if interrupt_requested[0]
    else None
  )
  interrupt_timer.start(200)

  if not args.startup and not args.debug:
    QTimer.singleShot(0, controller.show_started_notification)

  try:
    return app.exec()
  finally:
    interrupt_timer.stop()
    signal.signal(signal.SIGINT, previous_handler)


if __name__ == "__main__":
  sys.exit(main())
