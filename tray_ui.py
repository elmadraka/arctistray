from __future__ import annotations

from PySide6.QtCore import (
  Qt,
  QRectF,
  QTimer,
  Signal,
  QLocale,
  QSize,
)
from PySide6.QtGui import (
  QColor,
  QCursor,
  QIcon,
  QPainter,
  QPainterPath,
  QPen,
  QPixmap,
)
from PySide6.QtWidgets import (
  QApplication,
  QCheckBox,
  QComboBox,
  QFrame,
  QHBoxLayout,
  QLabel,
  QMessageBox,
  QSlider,
  QSystemTrayIcon,
  QVBoxLayout,
  QWidget,
  QToolButton,
  QStyle,
  QStyleOptionSlider,
  QStylePainter,
  QGraphicsDropShadowEffect,
)

from device_indicator import get_device_indicator, GRAY


TRANSLATIONS = {
  "es": {
    "charging": "Cargando",
    "output_restoration": "Restauración de salida",
    "automatic_output": "Automática (última salida)",
    "auto_input": "Cambiar entrada automáticamente",
    "no_input": "No",
    "selected_input": "Entrada configurada",
    "startup": "Iniciar con Windows",
    "exit": "Salir",
    "pin": "Fijar ventana",
    "unpin": "Desfijar ventana",
    "already_running": "Ya está funcionando.",
    "started": "Se ha iniciado correctamente.",
    "selected_output": "Salida configurada",
    "unavailable": "No disponible",
    "settings_save_failed": "No se ha podido guardar la configuración.",
    "startup_save_failed": "No se ha podido modificar el inicio automático.",
    "powered_on": "Encendidos",
    "powered_off": "Apagados",
    "no_connection": "Sin conexión",
    "battery": "Batería",
    "battery_critical": "Batería crítica",
    "battery_unknown": "Batería desconocida",
    "battery_low": "Batería baja en los auriculares.",
    "show_settings": "Mostrar ajustes",
    "hide_settings": "Ocultar ajustes",
    "critical_short": "Crítica",
    "notifications": "Notificaciones",
    "notify_windows_startup": "Al iniciarse Windows",
    "notify_audio_change": "Al cambiar de dispositivo de audio",
    "notify_low_battery": "Batería baja",
  },
  "en": {
    "charging": "Charging",
    "output_restoration": "Output restoration",
    "automatic_output": "Automatic (last output)",
    "auto_input": "Change input automatically",
    "no_input": "No",
    "selected_input": "Configured input",
    "startup": "Start with Windows",
    "exit": "Exit",
    "pin": "Pin window",
    "unpin": "Unpin window",
    "already_running": "Already running.",
    "started": "Started successfully.",
    "selected_output": "Configured output",
    "unavailable": "Unavailable",
    "settings_save_failed": "Settings could not be saved.",
    "startup_save_failed": "Automatic startup could not be changed.",
    "powered_on": "Powered on",
    "powered_off": "Powered off",
    "no_connection": "No connection",
    "battery": "Battery",
    "battery_critical": "Critical battery",
    "battery_unknown": "Unknown battery level",
    "battery_low": "Headset battery is low.",
    "show_settings": "Show settings",
    "hide_settings": "Hide settings",
    "critical_short": "Critical",
    "notifications": "Notifications",
    "notify_windows_startup": "When Windows starts",
    "notify_audio_change": "When audio devices change",
    "notify_low_battery": "Low battery",
  },
}


def _get_language():
  return (
    "es"
    if QLocale.system().name().lower().startswith("es")
    else "en"
  )

def _create_microphone_pixmap(
  color,
  size=24,
  *,
  crossed_out=False,
):
  pixmap = QPixmap(size, size)
  pixmap.fill(Qt.GlobalColor.transparent)

  painter = QPainter(pixmap)
  painter.setRenderHint(
    QPainter.RenderHint.Antialiasing
  )
  painter.scale(size / 24, size / 24)

  pen = QPen(QColor(color), 1.8)
  pen.setCapStyle(Qt.PenCapStyle.RoundCap)
  pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)

  painter.setPen(pen)
  painter.setBrush(Qt.BrushStyle.NoBrush)

  painter.drawRoundedRect(
    QRectF(9, 2, 6, 12),
    3,
    3,
  )

  path = QPainterPath()
  path.moveTo(5, 10)
  path.lineTo(5, 11)
  path.cubicTo(5, 15, 8, 18, 12, 18)
  path.cubicTo(16, 18, 19, 15, 19, 11)
  path.lineTo(19, 10)

  painter.drawPath(path)
  painter.drawLine(12, 18, 12, 22)
  painter.drawLine(8, 22, 16, 22)

  if crossed_out:
    painter.drawLine(3, 3, 21, 21)

  painter.end()

  return pixmap

def _create_app_icon() -> QIcon:
  pixmap = QPixmap(64, 64)
  pixmap.fill(Qt.GlobalColor.transparent)

  painter = QPainter(pixmap)
  painter.setRenderHint(
    QPainter.RenderHint.Antialiasing
  )

  palette = QApplication.palette()
  color = palette.color(palette.ColorRole.WindowText)

  pen = QPen(color, 5)
  pen.setCapStyle(Qt.PenCapStyle.RoundCap)
  pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)

  painter.setPen(pen)

  path = QPainterPath()
  path.moveTo(12, 35)
  path.cubicTo(12, 5, 52, 5, 52, 35)

  painter.drawPath(path)

  painter.drawRoundedRect(
    QRectF(8, 31, 11, 21),
    4,
    4,
  )

  painter.drawRoundedRect(
    QRectF(45, 31, 11, 21),
    4,
    4,
  )

  painter.end()

  return QIcon(pixmap)

def _create_device_icon(indicator, blink_on=True):
  pixmap = QPixmap(64, 64)
  pixmap.fill(Qt.GlobalColor.transparent)

  painter = QPainter(pixmap)
  painter.setRenderHint(
    QPainter.RenderHint.Antialiasing
  )

  color = QColor(
    GRAY
    if indicator.critical and not blink_on
    else indicator.color
  )

  pen = QPen(color, 4)
  pen.setCapStyle(Qt.PenCapStyle.RoundCap)
  pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)

  painter.setPen(pen)
  painter.setBrush(Qt.BrushStyle.NoBrush)

  if indicator.icon == "receiver":
    painter.drawRoundedRect(
      QRectF(13, 25, 38, 33),
      5,
      5,
    )

    painter.drawRoundedRect(
      QRectF(22, 7, 20, 18),
      2,
      2,
    )

    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(color)

    painter.drawRect(QRectF(26, 12, 4, 5))
    painter.drawRect(QRectF(34, 12, 4, 5))

  else:
    painter.drawRoundedRect(
      QRectF(4, 17, 50, 30),
      4,
      4,
    )

    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(color)

    painter.drawRoundedRect(
      QRectF(56, 24, 5, 16),
      2,
      2,
    )

    segments = {
      4: 3,
      3: 2,
      2: 1,
    }.get(indicator.battery_level, 0)

    for index in range(segments):
      painter.drawRoundedRect(
        QRectF(9 + index * 15, 22, 12, 20),
        1.5,
        1.5,
      )

    if indicator.charging:
      bolt = QPainterPath()
      bolt.moveTo(35, 10)
      bolt.lineTo(21, 34)
      bolt.lineTo(31, 34)
      bolt.lineTo(26, 54)
      bolt.lineTo(44, 28)
      bolt.lineTo(33, 28)
      bolt.closeSubpath()

      palette = QApplication.palette()

      painter.setPen(QPen(
        palette.color(palette.ColorRole.Window),
        3,
      ))

      painter.setBrush(color)
      painter.drawPath(bolt)

  painter.end()

  return QIcon(pixmap)


def _device_tooltip(indicator, language):
  translations = TRANSLATIONS[language]

  if indicator.icon == "receiver":
    detail = translations[indicator.status]

  elif indicator.critical:
    detail = translations["battery_critical"]

  elif indicator.battery_percent is not None:
    detail = (
      f'{translations["battery"]}: '
      f'{indicator.battery_percent}%'
    )

  else:
    detail = translations["battery_unknown"]

  if indicator.charging:
    detail += f' · {translations["charging"]}'

  return f"ArctisTray · {detail}"

class NotificationWindow(QWidget):
  def __init__(self, flags, *, on_click=None):
    super().__init__(None, flags)

    self._on_click = on_click
    self.setCursor(Qt.CursorShape.PointingHandCursor)

  def mousePressEvent(self, event):
    if event.button() == Qt.MouseButton.LeftButton:
      event.accept()
      return

    super().mousePressEvent(event)

  def mouseReleaseEvent(self, event):
    if event.button() == Qt.MouseButton.LeftButton:
      event.accept()

      callback = self._on_click
      self.close()

      if callback is not None:
        callback()

      return

    super().mouseReleaseEvent(event)

def show_notification(
  message_key,
  *,
  indicator=None,
  on_click=None,
  input_changed=False,
):
  notification = NotificationWindow(
    Qt.WindowType.Tool
    | Qt.WindowType.FramelessWindowHint
    | Qt.WindowType.WindowStaysOnTopHint
    | Qt.WindowType.WindowDoesNotAcceptFocus,
    on_click=on_click,
  )

  notification.setAttribute(
    Qt.WidgetAttribute.WA_ShowWithoutActivating
  )
  notification.setAttribute(
    Qt.WidgetAttribute.WA_TranslucentBackground
  )
  notification.setAttribute(
    Qt.WidgetAttribute.WA_DeleteOnClose
  )
  notification.setAttribute(
    Qt.WidgetAttribute.WA_QuitOnClose,
    False,
  )

  palette = QApplication.palette()
  dark = palette.color(palette.ColorRole.Window).lightness() < 128

  background = "#202124" if dark else "#fafafa"
  border = "#424448" if dark else "#d5d5d5"
  foreground = "#eeeeee" if dark else "#202124"
  secondary = "#b9bbbf" if dark else "#555555"

  card = QFrame()

  card.setAttribute(
    Qt.WidgetAttribute.WA_TransparentForMouseEvents
  )
  card.setObjectName("notificationCard")
  card.setMinimumHeight(64)
  card.setStyleSheet(
    "QFrame#notificationCard {"
    f"background-color: {background};"
    f"border: 1px solid {border};"
    "border-radius: 12px;"
    "}"
  )

  row = QHBoxLayout(card)
  row.setContentsMargins(14, 12, 14, 12)
  row.setSpacing(12)

  notification_icon = (
    _create_device_icon(indicator)
    if indicator is not None
    else _create_app_icon()
  )

  icon = QLabel()
  icon.setPixmap(notification_icon.pixmap(32, 32))
  row.addWidget(icon, 0, Qt.AlignmentFlag.AlignVCenter)

  content = QVBoxLayout()
  content.setSpacing(0)
  content.setAlignment(Qt.AlignmentFlag.AlignVCenter)

  title = QLabel("ArctisTray")
  title.setStyleSheet(
    f"color: {foreground}; font-weight: 600;"
  )

  translations = TRANSLATIONS[_get_language()]

  on_color = "#63b88a" if dark else "#25764c"

  message_color = (
    on_color
    if message_key == "powered_on"
    else secondary
  )

  microphone_visible = (
    message_key in ("powered_on", "powered_off")
    and input_changed
  )

  message = QLabel(translations[message_key])
  message.setStyleSheet(f"color: {message_color};")
  message.setWordWrap(False)

  minimum_width = max(
    message.fontMetrics().horizontalAdvance(translations[key])
    for key in ("started", "already_running", "battery_low")
  )

  microphone_size = 24

  if microphone_visible:
    minimum_width -= microphone_size + row.spacing()

  message.setMinimumWidth(max(0, minimum_width))

  content.addWidget(title)
  content.addWidget(message)
  row.addLayout(content, 1)

  if microphone_visible:
    microphone = QLabel()
    microphone.setObjectName("notificationMicrophone")
    microphone.setFixedSize(microphone_size, microphone_size)
    microphone.setPixmap(
      _create_microphone_pixmap(
        message_color,
        microphone_size,
        crossed_out=message_key == "powered_off",
      )
    )
    
    row.addWidget(
      microphone,
      0,
      Qt.AlignmentFlag.AlignVCenter,
    )

  layout = QVBoxLayout(notification)
  layout.setContentsMargins(0, 0, 0, 0)
  layout.addWidget(card)

  notification.setFixedWidth(max(300, layout.sizeHint().width()))
  notification.adjustSize()

  screen = QApplication.primaryScreen()

  if screen is not None:
    available = screen.availableGeometry()

    notification.move(
      max(
        available.left(),
        available.right() - notification.width() + 1 - 16,
      ),
      max(
        available.top(),
        available.bottom() - notification.height() + 1 - 16,
      ),
    )

  timer = QTimer(notification)
  timer.setSingleShot(True)
  timer.timeout.connect(notification.close)
  timer.start(3000)

  notification.show()

  return notification

class MixDialSlider(QSlider):
  def paintEvent(self, event):
    painter = QStylePainter(self)

    option = QStyleOptionSlider()
    self.initStyleOption(option)

    # Draw the slider groove
    option.subControls = QStyle.SubControl.SC_SliderGroove
    painter.drawComplexControl(
      QStyle.ComplexControl.CC_Slider,
      option,
    )

    groove = self.style().subControlRect(
      QStyle.ComplexControl.CC_Slider,
      option,
      QStyle.SubControl.SC_SliderGroove,
      self,
    )

    # Draw the center marker
    palette = self.palette()

    color = palette.color(
      palette.ColorRole.WindowText
    )

    if not self.isEnabled():
      color.setAlpha(100)

    painter.setPen(QPen(color, 2))
    painter.drawLine(
      groove.center().x() + 1,
      groove.top() - 3,
      groove.center().x() + 1,
      groove.bottom() + 3,
    )
    
    if not self.isEnabled():
      painter.end()
      return

    # Keep the handle centered around 50% for values from 45 to 55
    value = self.value()

    if value >= 95:
      visual_value = 100
    elif value <= 5:
      visual_value = 0
    elif 45 <= value <= 55:
      visual_value = 50
    else:
      visual_value = value

    # Draw the handle using the native slider geometry
    option.sliderPosition = visual_value
    option.sliderValue = visual_value
    option.subControls = QStyle.SubControl.SC_SliderHandle

    painter.drawComplexControl(
      QStyle.ComplexControl.CC_Slider,
      option,
    )

    painter.end()


class TrayPanel(QWidget):
  resized = Signal()

  def __init__(self, debug=False):
    window_flags = (
      Qt.WindowType.Tool
      | Qt.WindowType.WindowStaysOnTopHint
      if debug
      else Qt.WindowType.Popup
    ) | Qt.WindowType.FramelessWindowHint | Qt.WindowType.NoDropShadowWindowHint

    super().__init__(None, window_flags)

    self.debug = debug
    self.language = _get_language()
    self.translations = TRANSLATIONS[self.language]

    self.setWindowTitle("ArctisTray")
    self.setAttribute(
      Qt.WidgetAttribute.WA_TranslucentBackground
    )

    self._build_ui()
    self.update_theme()
    self.adjustSize()

  def _tr(self, key):
    return self.translations[key]

  def _set_notifications_expanded(self, expanded):
    self.notifications_container.setVisible(expanded)

    self.settings_container.layout().activate()
    self.card.layout().activate()
    self.layout().activate()
    self.adjustSize()

  def update_notification_settings(self, settings):
    self.notify_windows_startup.setChecked(
      settings.notify_windows_startup
    )

    self.notify_audio_change.setChecked(
      settings.notify_audio_change
    )

    self.notify_low_battery.setChecked(
      settings.notify_low_battery
    )

  def _quit_application(self):
    QApplication.quit()

  def update_audio_devices(self, catalog, settings):
    self._populate_audio_combo(
      self.output_combo,
      catalog,
      "output",
      settings.restore_output,
      self._tr("automatic_output"),
    )

    self._populate_audio_combo(
      self.input_combo,
      catalog,
      "input",
      settings.input_device if settings.auto_input else None,
      self._tr("no_input"),
    )

  def update_theme(self):
    palette = QApplication.palette()

    dark = (
      palette.color(
        palette.ColorRole.Window
      ).lightness() < 128
    )

    background = "#202124" if dark else "#fafafa"
    border = "#424448" if dark else "#d5d5d5"
    foreground = "#eeeeee" if dark else "#202124"
    separator = "#3a3b3e" if dark else "#dddddd"
    hover = "#383a3d" if dark else "#e5e5e5"

    self._muted_color = (
      "#b9bbbf" if dark else "#555555"
    )

    self._on_color = (
      "#63b88a" if dark else "#25764c"
    )

    version_color = (
      "#96999d" if dark else "#777777"
    )

    self.card.setStyleSheet(
      "QFrame#trayCard {"
      f"background-color: {background};"
      f"border: 1px solid {border};"
      "border-radius: 12px;"
      "}"
      "QFrame#panelSeparator {"
      f"background-color: {separator};"
      "border: none;"
      "}"
      "QToolButton {"
      "border: none;"
      "border-radius: 6px;"
      "padding: 3px;"
      "}"
      "QToolButton:hover, QToolButton:checked {"
      f"background-color: {hover};"
      "}"
    )

    self.device_name.setStyleSheet(
      f"color: {foreground};"
      "font-size: 14px;"
      "font-weight: 600;"
    )

    self.connection_status.setStyleSheet(
      f"color: {self._muted_color};"
    )

    self.battery_value.setStyleSheet(
      f"color: {foreground};"
      "font-size: 11px;"
    )

    self.version.setStyleSheet(
      f"color: {version_color};"
      "font-size: 10px;"
    )

    self.brand_icon.setPixmap(
      _create_app_icon().pixmap(30, 30)
    )

    self.chat_icon.setPixmap(
      self._draw_icon("headset", 24)
    )

    self.game_icon.setPixmap(
      self._draw_icon("game", 24)
    )

    self.settings_button.setIcon(
      QIcon(self._draw_icon("settings", 24))
    )

    self.exit_button.setIcon(
      QIcon(self._draw_icon("power", 24))
    )

    self.mixdial_slider.update()

  def _set_settings_expanded(self, expanded):
    if not expanded:
      self.notifications_button.setChecked(False)

    self.settings_container.setVisible(expanded)
    self.exit_button.setVisible(expanded)

    self.settings_button.setToolTip(
      self._tr(
        "hide_settings" if expanded
        else "show_settings"
      )
    )

    self.card.layout().activate()
    self.layout().activate()
    self.adjustSize()

  def _populate_audio_combo(
    self,
    combo,
    catalog,
    flow,
    selected_id,
    empty_text,
  ):
    combo.clear()
    combo.addItem(empty_text, None)

    selected_index = 0

    for device in catalog.get(f"{flow}s", []):
      endpoint_id = device["id"]
      combo.addItem(device["name"], endpoint_id)

      if selected_id and endpoint_id.casefold() == selected_id.casefold():
        selected_index = combo.count() - 1

    if selected_id is not None and selected_index == 0:
      name = self._tr(f"selected_{flow}")

      for device in catalog.get("devices", []):
        endpoint_id = device.get("id")

        if (
          device.get("flow") == flow
          and endpoint_id
          and endpoint_id.casefold() == selected_id.casefold()
        ):
          name = device["name"]
          break

      combo.addItem(
        f"{name} ({self._tr('unavailable')})",
        selected_id,
      )
      selected_index = combo.count() - 1

    combo.setCurrentIndex(selected_index)

  def show_settings_save_error(self):
    QMessageBox.warning(
      self,
      "ArctisTray",
      self._tr("settings_save_failed"),
    )

  def show_startup_save_error(self):
    QMessageBox.warning(
      self,
      "ArctisTray",
      self._tr("startup_save_failed"),
    )

  def update_device_state(self, device_name, state):
    self.device_name.setText(device_name)

    game = state.mixdial_game
    chat = state.mixdial_chat

    valid = (
      state.dongle_connected
      and state.headset_on == "on"
      and not state.usb_connected
      and game is not None
      and chat is not None
    )

    self.mixdial_slider.setEnabled(valid)
    self.chat_icon.setEnabled(valid)
    self.game_icon.setEnabled(valid)

    if valid:
      value = round(50 + (game - chat) / 2)

      self.mixdial_slider.setValue(
        max(0, min(100, value))
      )

  def update_indicator(self, indicator):
    self.connection_status.setText(
      self._tr(indicator.status)
    )

    color = (
      self._on_color
      if indicator.status == "powered_on"
      else self._muted_color
    )

    self.connection_status.setStyleSheet(
      f"color: {color};"
    )

    value = ""

    if indicator.icon == "battery":
      if indicator.critical:
        value = self._tr("critical_short")

      elif indicator.battery_percent is not None:
        value = f"{indicator.battery_percent} %"
        
      else:
        value = "—"

    self.battery_value.setText(value)
    self.battery_value.setVisible(
      indicator.icon == "battery"
    )

    self.status_icon.setToolTip(
      _device_tooltip(indicator, self.language)
    )

  def set_indicator_icon(self, icon):
    self.status_icon.setPixmap(
      icon.pixmap(32, 32)
    )

  def resizeEvent(self, event):
    super().resizeEvent(event)
    self.resized.emit()

  def _set_pinned(self, pinned: bool):
    self.pin_button.setToolTip(
      self._tr("unpin") if pinned else self._tr("pin")
    )

    position = self.pos()
    self.hide()
    self.setWindowFlags(
      (
        Qt.WindowType.Tool | Qt.WindowType.WindowStaysOnTopHint
        if pinned else Qt.WindowType.Popup
      ) | Qt.WindowType.FramelessWindowHint
    )
    self.move(position)
    self.show()
    self.raise_()
    self.activateWindow()

  def _build_ui(self):
    root = QVBoxLayout(self)
    root.setContentsMargins(18, 18, 18, 22)
    root.setSpacing(0)
    root.setSizeConstraint(
      QVBoxLayout.SizeConstraint.SetFixedSize
    )

    self.card = QFrame()
    self.card.setObjectName("trayCard")
    self.card.setFixedWidth(320)

    layout = QVBoxLayout(self.card)
    layout.setContentsMargins(14, 14, 14, 10)
    layout.setSpacing(10)

    shadow = QGraphicsDropShadowEffect(self.card)
    shadow.setBlurRadius(16)
    shadow.setOffset(0, 3)
    shadow.setColor(QColor(0, 0, 0, 100))

    self.card.setGraphicsEffect(shadow)

    root.addWidget(self.card)

    # Device header
    header = QHBoxLayout()
    header.setSpacing(10)

    self.brand_icon = QLabel()
    self.brand_icon.setFixedSize(30, 30)
    header.addWidget(
      self.brand_icon,
      0,
      Qt.AlignmentFlag.AlignVCenter,
    )

    device_info = QVBoxLayout()
    device_info.setSpacing(2)

    self.device_name = QLabel("ArctisTray")
    self.device_name.setWordWrap(True)

    self.connection_status = QLabel(
      self._tr("no_connection")
    )

    device_info.addWidget(self.device_name)
    device_info.addWidget(self.connection_status)

    header.addLayout(device_info, 1)

    status_container = QWidget()
    status_container.setFixedWidth(54)
    status_container.setMinimumHeight(49)

    status_layout = QVBoxLayout(status_container)
    status_layout.setContentsMargins(0, 0, 0, 0)
    status_layout.setSpacing(0)
    status_layout.setAlignment(
      Qt.AlignmentFlag.AlignCenter
    )

    self.status_icon = QLabel()
    self.status_icon.setFixedSize(32, 32)
    self.status_icon.setAlignment(
      Qt.AlignmentFlag.AlignCenter
    )

    self.battery_value = QLabel()
    self.battery_value.setAlignment(
      Qt.AlignmentFlag.AlignCenter
    )
    self.battery_value.hide()

    status_layout.addWidget(
      self.status_icon,
      0,
      Qt.AlignmentFlag.AlignHCenter,
    )

    status_layout.addWidget(self.battery_value)

    header.addWidget(status_container)

    layout.addLayout(header)
    layout.addWidget(self._separator())

    # MixDial
    mixdial = QHBoxLayout()
    mixdial.setSpacing(10)

    self.chat_icon = QLabel()
    self.chat_icon.setAlignment(
      Qt.AlignmentFlag.AlignCenter
    )

    self.game_icon = QLabel()
    self.game_icon.setAlignment(
      Qt.AlignmentFlag.AlignCenter
    )

    self.mixdial_slider = MixDialSlider(
      Qt.Orientation.Horizontal
    )
    self.mixdial_slider.setRange(0, 100)
    self.mixdial_slider.setValue(50)
    self.mixdial_slider.setEnabled(False)
    self.mixdial_slider.setFocusPolicy(
      Qt.FocusPolicy.NoFocus
    )
    self.mixdial_slider.setAttribute(
      Qt.WidgetAttribute.WA_TransparentForMouseEvents,
      True,
    )

    self.chat_icon.setEnabled(False)
    self.game_icon.setEnabled(False)

    mixdial.addWidget(self.chat_icon)
    mixdial.addWidget(self.mixdial_slider, 1)
    mixdial.addWidget(self.game_icon)

    layout.addLayout(mixdial)

    # Expandable settings
    self.settings_container = QWidget()

    audio_layout = QVBoxLayout(self.settings_container)
    audio_layout.setContentsMargins(0, 0, 0, 0)
    audio_layout.setSpacing(9)

    audio_layout.addWidget(self._separator())

    audio_layout.addWidget(
      self._section_title(
        self._tr("output_restoration")
      )
    )

    self.output_container, self.output_combo = self._add_combo(
      audio_layout,
      [self._tr("automatic_output")],
    )

    audio_layout.addWidget(
      self._section_title(self._tr("auto_input"))
    )

    self.input_container, self.input_combo = self._add_combo(
      audio_layout,
      [self._tr("no_input")],
    )

    audio_layout.addWidget(self._separator())

    self.startup = QCheckBox(self._tr("startup"))
    audio_layout.addWidget(self.startup)

    self.notifications_button = QToolButton()
    self.notifications_button.setCheckable(True)
    self.notifications_button.setText(
      self._tr("notifications")
    )
    self.notifications_button.setToolButtonStyle(
      Qt.ToolButtonStyle.ToolButtonTextOnly
    )

    notifications_header = QHBoxLayout()
    notifications_header.setContentsMargins(0, 0, 0, 0)
    notifications_header.addStretch()
    notifications_header.addWidget(
      self.notifications_button
    )

    audio_layout.addLayout(notifications_header)

    self.notifications_container = QWidget()

    notifications_layout = QVBoxLayout(
      self.notifications_container
    )
    notifications_layout.setContentsMargins(14, 0, 0, 0)
    notifications_layout.setSpacing(6)

    self.notify_windows_startup = QCheckBox(
      self._tr("notify_windows_startup")
    )

    self.notify_audio_change = QCheckBox(
      self._tr("notify_audio_change")
    )

    self.notify_low_battery = QCheckBox(
      self._tr("notify_low_battery")
    )

    notifications_layout.addWidget(
      self.notify_windows_startup
    )
    notifications_layout.addWidget(
      self.notify_audio_change
    )
    notifications_layout.addWidget(
      self.notify_low_battery
    )

    audio_layout.addWidget(self.notifications_container)
    self.notifications_container.hide()

    self.notifications_button.toggled.connect(
      self._set_notifications_expanded
    )

    audio_layout.addWidget(self._separator())

    layout.addWidget(self.settings_container)
    self.settings_container.hide()

    # Footer
    footer = QHBoxLayout()
    footer.setSpacing(0)

    left_container = QWidget()
    left_container.setFixedWidth(88)

    left_layout = QHBoxLayout(left_container)
    left_layout.setContentsMargins(0, 0, 0, 0)
    left_layout.setSpacing(2)

    if self.debug:
      self.pin_button = QToolButton()
      self.pin_button.setText("📌")
      self.pin_button.setFixedSize(26, 26)
      self.pin_button.setCheckable(True)
      self.pin_button.setChecked(True)
      self.pin_button.setToolTip(
        self._tr("unpin")
      )
      self.pin_button.toggled.connect(
        self._set_pinned
      )

      left_layout.addWidget(self.pin_button)

    self.exit_button = QToolButton()
    self.exit_button.setText(self._tr("exit"))
    self.exit_button.setIconSize(QSize(14, 14))
    self.exit_button.setToolButtonStyle(
      Qt.ToolButtonStyle.ToolButtonTextBesideIcon
    )
    self.exit_button.clicked.connect(
      self._quit_application
    )
    self.exit_button.hide()

    left_layout.addWidget(self.exit_button)
    left_layout.addStretch()

    footer.addWidget(left_container)

    self.version = QLabel("v1.3.0")
    self.version.setAlignment(
      Qt.AlignmentFlag.AlignCenter
    )

    footer.addWidget(self.version, 1)

    right_container = QWidget()
    right_container.setFixedWidth(88)

    right_layout = QHBoxLayout(right_container)
    right_layout.setContentsMargins(0, 0, 0, 0)

    self.settings_button = QToolButton()
    self.settings_button.setFixedSize(28, 28)
    self.settings_button.setIconSize(QSize(20, 20))
    self.settings_button.setCheckable(True)
    self.settings_button.setToolTip(
      self._tr("show_settings")
    )
    self.settings_button.toggled.connect(
      self._set_settings_expanded
    )

    right_layout.addStretch()
    right_layout.addWidget(self.settings_button)

    footer.addWidget(right_container)

    layout.addLayout(footer)

  def _draw_icon(self, name: str, size: int) -> QPixmap:
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(
      QPainter.RenderHint.Antialiasing
    )

    painter.scale(size / 24, size / 24)

    color = self.palette().color(
      self.palette().ColorRole.WindowText
    )

    pen = QPen(color, 1.8)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)

    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)

    if name == "game":
      painter.drawRoundedRect(
        QRectF(2, 7, 20, 12),
        5,
        5,
      )
      painter.drawLine(4, 13, 10, 13)
      painter.drawLine(7, 10, 7, 16)
      painter.drawEllipse(15, 10, 2, 2)
      painter.drawEllipse(18, 14, 2, 2)

    elif name == "headset":
      path = QPainterPath()
      path.moveTo(3, 13)
      path.cubicTo(3, 1, 21, 1, 21, 13)

      painter.drawPath(path)
      painter.drawRoundedRect(
        QRectF(2, 11, 5, 9),
        2,
        2,
      )
      painter.drawRoundedRect(
        QRectF(17, 11, 5, 9),
        2,
        2,
      )
      painter.drawLine(17, 19, 14, 22)
      painter.drawLine(14, 22, 11, 22)

    elif name == "settings":
      painter.drawEllipse(QRectF(5, 5, 14, 14))
      painter.drawEllipse(QRectF(9, 9, 6, 6))

      for angle in range(0, 360, 45):
        painter.save()
        painter.translate(12, 12)
        painter.rotate(angle)
        painter.drawLine(0, -10, 0, -7)
        painter.restore()

    elif name == "power":
      painter.drawArc(
        QRectF(4, 4, 16, 16),
        135 * 16,
        270 * 16,
      )
      painter.drawLine(12, 2, 12, 12)

    painter.end()

    return pixmap

  def _separator(self):
    line = QFrame()
    line.setObjectName("panelSeparator")
    line.setFixedHeight(1)

    return line

  def _section_title(self, text: str):
    label = QLabel(text)
    label.setStyleSheet("font-weight: 600;")
    return label

  def _add_combo(
    self,
    layout: QVBoxLayout,
    options: list[str],
  ) -> tuple[QWidget, QComboBox]:
    container = QWidget()
    row = QHBoxLayout(container)
    row.setContentsMargins(0, 0, 0, 0)

    combo = QComboBox()
    combo.addItems(options)

    combo.setSizeAdjustPolicy(
      QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
    )

    combo.setMinimumContentsLength(12)
    combo.currentTextChanged.connect(combo.setToolTip)

    row.addWidget(combo, 1)
    layout.addWidget(container)

    return container, combo

class TrayController:
  def __init__(self, app: QApplication, debug=False, show_panel=True):
    self.app = app
    self.panel = TrayPanel(debug=debug)
    self.panel.resized.connect(self._on_panel_resized)

    self._indicator = None
    self._blink_on = True

    self._blink_timer = QTimer(app)
    self._blink_timer.timeout.connect(self._toggle_blink)

    self.tray = QSystemTrayIcon()
    self.tray.setIcon(_create_app_icon())
    self.tray.setToolTip("ArctisTray")

    self.tray.activated.connect(
      self._on_tray_activated
    )

    self.tray.show()

    if show_panel:
      self.show_panel()

    if hasattr(app, "paletteChanged"):
      app.paletteChanged.connect(self._on_palette_changed)

  def _on_palette_changed(self, *_args):
    self.panel.update_theme()

    if self._indicator is not None:
      self.panel.update_indicator(self._indicator)

    self._update_icon()

  def _on_panel_resized(self):
    if self.panel.isVisible():
      self._position_panel()

  def update_device_state(self, device_name, state):
    self.panel.update_device_state(device_name, state)

    indicator = get_device_indicator(state)

    if indicator == self._indicator:
      return

    self._indicator = indicator
    self.panel.update_indicator(indicator)

    if indicator.critical:
      if not self._blink_timer.isActive():
        self._blink_on = True
        self._blink_timer.start(500)
    else:
      self._blink_timer.stop()
      self._blink_on = True

    self.tray.setToolTip(
      _device_tooltip(indicator, self.panel.language)
    )

    self._update_icon()

  def _toggle_blink(self):
    if self._indicator is None or not self._indicator.critical:
      return

    self._blink_on = not self._blink_on
    self._update_icon()

  def _update_icon(self, *_args):
    if self._indicator is None:
      self.tray.setIcon(_create_app_icon())
      return

    icon = _create_device_icon(
      self._indicator,
      blink_on=self._blink_on,
    )

    self.tray.setIcon(icon)
    self.panel.set_indicator_icon(icon)

  def _on_tray_activated(self, reason):
    if reason == QSystemTrayIcon.ActivationReason.Trigger:
      self.toggle_panel(expanded=False)

    elif reason == QSystemTrayIcon.ActivationReason.Context:
      self.toggle_panel(expanded=True)

  def toggle_panel(self, *, expanded=False):
    if (
      self.panel.isVisible()
      and self.panel.settings_button.isChecked() == expanded
    ):
      self.panel.hide()
      return

    self.show_panel(expanded=expanded)

  def show_panel(self, *, expanded=False):
    self.panel.settings_button.setChecked(expanded)
    self.panel.adjustSize()
    self._position_panel()
    self.panel.show()
    self.panel.activateWindow()

  def _position_panel(self):
    tray_rect = self.tray.geometry()

    if tray_rect.isValid() and not tray_rect.isEmpty():
      anchor = tray_rect.center()
    else:
      anchor = QCursor.pos()

    screen = self.app.screenAt(anchor)

    if screen is None:
      screen = self.app.primaryScreen()

    if screen is None:
      return

    available = screen.availableGeometry()

    x = anchor.x() - self.panel.width() // 2

    if anchor.y() > available.center().y():
      y = anchor.y() - self.panel.height() - 8
    else:
      y = anchor.y() + 8

    x = max(
      available.left(),
      min(x, available.right() - self.panel.width() + 1),
    )

    y = max(
      available.top(),
      min(y, available.bottom() - self.panel.height() + 1),
    )

    self.panel.move(x, y)
