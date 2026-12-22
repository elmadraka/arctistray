import argparse
import queue
import signal
import sys

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QSystemTrayIcon

from arctis_device import ArctisDevice
from audio_controller import AudioController
from tray_ui import TrayController, show_notification
from windows_single_instance import single_instance
from app_settings import load_settings, portable_path, save_settings
from dataclasses import replace
from device_indicator import BatteryWarning, get_device_indicator

from windows_startup import (
  is_startup_supported,
  is_startup_enabled,
  set_startup_enabled,
)

import logging

logger = logging.getLogger(__name__)


def configure_logging(debug):
  if not debug:
    return

  log_path = portable_path("_log.log")
  
  logging.basicConfig(
    filename=log_path,
    filemode="w",
    encoding="utf-8",
    level=logging.DEBUG,
    format="%(asctime)s [%(levelname)s] [%(threadName)s] %(name)s: %(message)s",
    force=True,
  )

  logger.info("ArctisTray debug mode started.")

def configure_startup(panel):
  checkbox = panel.startup
  checkbox.setEnabled(False)

  if not is_startup_supported():
    return

  try:
    checkbox.setChecked(is_startup_enabled())
  except OSError:
    logger.exception("Failed to read startup registration.")
    return

  checkbox.setEnabled(True)

  def on_startup_changed(checked):
    try:
      set_startup_enabled(checked)
    except OSError:
      logger.exception("Failed to change startup registration.")
      checkbox.setChecked(not checked)
      panel.show_startup_save_error()

  checkbox.clicked.connect(on_startup_changed)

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
        app.setQuitOnLastWindowClosed(False)

        notification = show_notification("already_running")
        notification.destroyed.connect(app.quit)
        app.exec()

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

  configure_startup(controller.panel)

  settings = load_settings()
  audio_catalog = {}

  controller.panel.update_audio_devices(audio_catalog, settings)
  controller.panel.update_notification_settings(settings)

  pending_events = queue.Queue()
  battery_warning = BatteryWarning()
  notification = None

  def show_app_notification(message_key, **kwargs):
    nonlocal notification

    if notification is not None:
      notification.close()

    current = show_notification(
      message_key,
      on_click=controller.show_panel,
      **kwargs,
    )
    notification = current

    def clear_notification(*_args):
      nonlocal notification

      if notification is current:
        notification = None

    current.destroyed.connect(clear_notification)

  def on_device_event(event):
    pending_events.put(("device", event.state))

  device = ArctisDevice(
    "arctis_7_plus.yml",
    on_event=on_device_event,
    battery_estimated_percent=settings.battery_estimated_percent,
    battery_autonomy_hours=settings.battery_autonomy_hours,
  )

  audio_controller = AudioController(
    device,
    settings=settings,
  )

  def on_audio_event(_controller, event, **payload):
    if event == "audio_devices_changed":
      pending_events.put(("audio_catalog", payload["catalog"]))

    elif event == "automatic_audio_changed":
      pending_events.put((
        "audio_changed",
        (payload, device.state),
      ))

  audio_controller.add_listener(on_audio_event)

  def apply_settings(updated_settings):
    nonlocal settings

    if updated_settings == settings:
      return

    try:
      save_settings(updated_settings)
    except OSError:
      logger.exception("Failed to save settings.")
      controller.panel.update_audio_devices(audio_catalog, settings)
      controller.panel.update_notification_settings(settings)
      controller.panel.show_settings_save_error()
      return

    settings = updated_settings
    audio_controller.update_settings(settings)

  def save_battery_estimate(state):
    nonlocal settings

    autonomy = getattr(
      state,
      "battery_autonomy_hours",
      None,
    )

    if autonomy is None:
      return

    updated_settings = replace(
      settings,
      battery_estimated_percent=state.battery_estimated_percent,
      battery_autonomy_hours=autonomy,
    )

    if updated_settings == settings:
      return

    try:
      save_settings(updated_settings)
    except OSError:
      logger.exception("Failed to save battery estimate.")
      return

    settings = updated_settings

  def on_restore_output_changed(index):
    apply_settings(replace(
      settings,
      restore_output=controller.panel.output_combo.itemData(index),
    ))

  def on_input_device_changed(index):
    endpoint_id = controller.panel.input_combo.itemData(index)

    apply_settings(replace(
      settings,
      auto_input=endpoint_id is not None,
      input_device=endpoint_id,
    ))

  controller.panel.output_combo.activated.connect(
    on_restore_output_changed
  )

  controller.panel.input_combo.activated.connect(
    on_input_device_changed
  )

  for key in (
    "notify_windows_startup",
    "notify_audio_change",
    "notify_low_battery",
  ):
    checkbox = getattr(controller.panel, key)

    checkbox.clicked.connect(
      lambda checked, key=key: apply_settings(
        replace(settings, **{key: checked})
      )
    )

  try:
    audio_controller.start()
  except Exception:
    audio_controller.stop()
    device.stop()
    raise

  controller.update_device_state(
    device.name,
    device.state,
  )

  def refresh_device_state():
    nonlocal audio_catalog

    device_changed = False
    catalog_changed = False
    notify_low_battery = False
    audio_change = None

    while True:
      try:
        event, payload = pending_events.get_nowait()
      except queue.Empty:
        break

      if event == "device":
        device_changed = True

        if (
          not payload.dongle_connected
          or payload.headset_on == "off"
        ):
          save_battery_estimate(payload)

        if battery_warning.update(payload):
          notify_low_battery = True

      elif event == "audio_changed":
        change, state = payload

        if (
          change["activated"]
          and change["output_changed"]
          and battery_warning.update(
            state,
            output_activated=True,
          )
        ):
          notify_low_battery = True
          
        if change["output_changed"] or change["input_changed"]:
          audio_change = change

      elif event == "audio_catalog":
        audio_catalog = payload
        catalog_changed = True

    if device_changed:
      controller.update_device_state(
        device.name,
        device.state,
      )

    if catalog_changed:
      controller.panel.update_audio_devices(
        audio_catalog,
        settings,
      )

    if notify_low_battery and settings.notify_low_battery:
      indicator = get_device_indicator(device.state)

      if indicator.critical:
        logger.debug(
          "Showing low battery notification: level=%r charging=%r",
          indicator.battery_level,
          indicator.charging,
        )

        show_app_notification(
          "battery_low",
          indicator=indicator,
        )
        return

    if settings.notify_audio_change and audio_change is not None:
      activated = audio_change["activated"]
            
      show_app_notification(
        "powered_on" if activated else "powered_off",
        input_changed=audio_change["input_changed"],
      )

  update_timer = QTimer(app)
  update_timer.timeout.connect(refresh_device_state)
  update_timer.start(50)

  def stop_components():
    audio_controller.stop()
    device.stop()
    save_battery_estimate(device.state)
    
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

  if args.startup:
    if settings.notify_windows_startup:
      show_app_notification("started")


  elif not args.debug:
    show_app_notification("started")

  try:
    return app.exec()
  finally:
    interrupt_timer.stop()
    signal.signal(signal.SIGINT, previous_handler)

if __name__ == "__main__":
  sys.exit(main())
