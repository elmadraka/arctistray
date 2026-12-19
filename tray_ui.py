from __future__ import annotations

import signal
import sys

from PySide6.QtCore import (
  Qt,
  QRectF,
  QTimer,
  Signal,
  QLocale,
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
  QPushButton,
  QToolButton,
  QGridLayout,
  QStyle,
  QStyleOptionSlider,
  QStylePainter,
)

from device_indicator import get_device_indicator, GRAY


TRANSLATIONS = {
  "es": {
    "unknown": "Desconocido",
    "connected": "Conectado",
    "disconnected": "Desconectado",
    "charging": "Cargando",
    "charged": "Cargado",
    "discharging": "Descargando",
    "dongle": "Recept. USB",
    "usb_cable": "Cable USB",
    "output_restoration": "Restauración de salida",
    "automatic_output": "Automática (última salida)",
    "auto_input": "Cambiar entrada automáticamente",
    "select_input": "Seleccionar micrófono",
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
  },
  "en": {
    "unknown": "Unknown",
    "connected": "Connected",
    "disconnected": "Disconnected",
    "charging": "Charging",
    "charged": "Fully charged",
    "discharging": "Discharging",
    "dongle": "USB receiver",
    "usb_cable": "USB cable",
    "output_restoration": "Output restoration",
    "automatic_output": "Automatic (last output)",
    "auto_input": "Change input automatically",
    "select_input": "Select microphone",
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
  },
}


def _get_language():
  return (
    "es"
    if QLocale.system().name().lower().startswith("es")
    else "en"
  )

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

def show_notification(message_key, *, indicator=None):
  notification = QWidget(
    None,
    Qt.WindowType.Tool
    | Qt.WindowType.FramelessWindowHint
    | Qt.WindowType.WindowStaysOnTopHint
    | Qt.WindowType.WindowDoesNotAcceptFocus,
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

  message = QLabel(translations[message_key])
  message.setStyleSheet(f"color: {secondary};")
  message.setWordWrap(False)

  message.setMinimumWidth(
    max(
      message.fontMetrics().horizontalAdvance(translations[key])
      for key in ("started", "already_running", "battery_low")
    )
  )
  
  content.addWidget(title)
  content.addWidget(message)
  row.addLayout(content, 1)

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
    painter.setPen(QPen(QColor("white"), 2))
    painter.drawLine(
      groove.center().x() + 1,
      groove.top() - 3,
      groove.center().x() + 1,
      groove.bottom() + 3,
    )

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
    ) | Qt.WindowType.FramelessWindowHint

    super().__init__(None, window_flags)

    self.debug = debug
    self.language = _get_language()
    self.translations = TRANSLATIONS[self.language]

    self.setWindowTitle("ArctisTray")
    self.setMinimumWidth(400)

    self._build_ui()
    self.adjustSize()

  def _tr(self, key):
    return self.translations[key]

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
      settings.input_device,
      self._tr("select_input"),
    )

    self.auto_input.setChecked(settings.auto_input)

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

    # Headset connection
    if state.headset_on == "on":
      self.connection_status.setText(self._tr("connected"))
    elif state.headset_on == "off":
      self.connection_status.setText(self._tr("disconnected"))
    else:
      self.connection_status.setText(self._tr("unknown"))

    # Dongle connection
    self.dongle_detail.setText(
      self._tr("connected")
      if state.dongle_connected
      else self._tr("disconnected")
    )

    # USB cable connection
    if state.usb_connected is None:
      self.usb_detail.setText(self._tr("unknown"))
    else:
      self.usb_detail.setText(
        self._tr("connected")
        if state.usb_connected
        else self._tr("disconnected")
      )

    # Battery level
    if state.battery_level in (2, 3, 4):
      percentage = round(state.battery_level / 4 * 100)
      self.battery_value.setText(f"{percentage}%")
    else:
      self.battery_value.setText("--")

    # Battery status
    battery_status = {
      "charging": self._tr("charging"),
      "fully_charged": self._tr("charged"),
      "discharging": self._tr("discharging"),
    }

    self.battery_status.setText(
      battery_status.get(state.battery_status, self._tr("unknown"))
    )

    # MixDial
    game = state.mixdial_game
    chat = state.mixdial_chat

    if game is not None and chat is not None:
      value = round(50 + (game - chat) / 2)
      self.mixdial_slider.setValue(
        max(0, min(100, value))
      )
    else:
      self.mixdial_slider.setValue(50)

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
    root.setContentsMargins(0, 0, 0, 0)
    root.setSpacing(12)
    root.setSizeConstraint(
      QVBoxLayout.SizeConstraint.SetFixedSize
    )

    # Top content
    top_container = QWidget()
    top_layout = QVBoxLayout(top_container)
    top_layout.setContentsMargins(18, 16, 18, 0)
    top_layout.setSpacing(12)

    # Device header
    header = QHBoxLayout()

    self.device_name = QLabel()
    self.device_name.setStyleSheet(
      "font-size: 16px; font-weight: 600;"
    )

    self.connection_status = QLabel("Desconocido")
    self.connection_status.setAlignment(
      Qt.AlignmentFlag.AlignRight
    )

    header.addWidget(self.device_name)
    header.addStretch()
    header.addWidget(self.connection_status)

    top_layout.addLayout(header)

    # Connection and battery status
    device_info = QWidget()
    device_info_layout = QGridLayout(device_info)
    device_info_layout.setContentsMargins(0, 18, 0, 18)
    device_info_layout.setHorizontalSpacing(0)
    device_info_layout.setVerticalSpacing(36)

    for column in range(6):
      device_info_layout.setColumnStretch(column, 1)

    device_info_layout.addWidget(
      self._status_column(
        "usb", self._tr("dongle"), self._tr("connected")
      ),
      0, 0, 1, 2,
    )

    device_info_layout.addWidget(
      self._status_column(
        "cable", self._tr("usb_cable"), self._tr("disconnected")
      ),
      0, 2, 1, 2,
    )

    device_info_layout.addWidget(
      self._status_column(
        "battery", "75%", self._tr("charging")
      ),
      0, 4, 1, 2,
    )

    chat_icon = QLabel()
    chat_icon.setPixmap(self._draw_icon("headset", 24))
    chat_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)

    game_icon = QLabel()
    game_icon.setPixmap(self._draw_icon("game", 24))
    game_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)

    self.mixdial_slider = MixDialSlider(
      Qt.Orientation.Horizontal
    )
    self.mixdial_slider.setRange(0, 100)

    total = 70 + 30
    self.mixdial_slider.setValue(
      round(70 / total * 100) if total > 0 else 50
    )
    self.mixdial_slider.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    self.mixdial_slider.setAttribute(
      Qt.WidgetAttribute.WA_TransparentForMouseEvents,
      True,
    )

    device_info_layout.addWidget(chat_icon, 1, 0)
    device_info_layout.addWidget(self.mixdial_slider, 1, 1, 1, 4)
    device_info_layout.addWidget(game_icon, 1, 5)

    top_layout.addWidget(device_info)
    root.addWidget(top_container)

    # First full-width separator
    root.addWidget(self._separator(margin_y=6))

    # Audio content
    audio_container = QWidget()
    audio_layout = QVBoxLayout(audio_container)
    audio_layout.setContentsMargins(18, 0, 18, 0)
    audio_layout.setSpacing(12)


    audio_layout.addWidget(
      self._section_title(self._tr("output_restoration"))
    )

    self.output_container, self.output_combo = self._add_combo(
      audio_layout,
      None,
      [
        self._tr("automatic_output"),
      ],
    )

    self.auto_input = QCheckBox(
      self._tr("auto_input")
    )
    audio_layout.addWidget(self.auto_input)

    self.input_container, self.input_combo = self._add_combo(
      audio_layout,
      None,
      [
        self._tr("select_input"),
      ],
    )

    self.input_container.hide()
    self.auto_input.toggled.connect(
      self.input_container.setVisible
    )

    self.startup = QCheckBox(self._tr("startup"))
    self.startup.setChecked(False)
    audio_layout.addWidget(self.startup)

    root.addWidget(audio_container)

    # Second full-width separator
    root.addWidget(self._separator(margin_y=6))

    # Footer
    footer_container = QWidget()
    footer_layout = QVBoxLayout(footer_container)
    footer_layout.setContentsMargins(18, 0, 18, 18)
    footer_layout.setSpacing(0)

    footer_buttons = QHBoxLayout()
    footer_buttons.setSpacing(8)

    if self.debug:
      self.pin_button = QToolButton()
      self.pin_button.setText("📌")
      self.pin_button.setCheckable(True)
      self.pin_button.setChecked(True)
      self.pin_button.setToolTip(self._tr("unpin"))
      self.pin_button.toggled.connect(self._set_pinned)

      footer_buttons.addWidget(self.pin_button)

    exit_button = QPushButton(self._tr("exit"))
    exit_button.clicked.connect(self._quit_application)
    footer_buttons.addWidget(exit_button, 1)

    footer_layout.addLayout(footer_buttons)

    version = QLabel("v1.2")
    version.setStyleSheet(
      "font-size: 8px;"
      "color: #707070;"
    )

    version.setParent(footer_container)
    version.adjustSize()

    QTimer.singleShot(0, lambda: (
      version.move(
        footer_container.width() - version.width() - 18,
        footer_container.height() - version.height() - 6
      ),
      version.raise_()
    ))

    root.addWidget(footer_container)



  def _status_column(
    self,
    icon_name: str,
    title: str,
    detail: str,
  ) -> QWidget:
    container = QWidget()
    layout = QVBoxLayout(container)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(3)
    layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

    icon = QLabel()
    icon.setPixmap(self._draw_icon(icon_name, 24))

    title_label = QLabel(title)
    title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    title_label.setStyleSheet("font-weight: 600;")

    detail_label = QLabel(detail)
    detail_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    detail_label.setStyleSheet("font-size: 10px;")

    if icon_name == "usb":
      self.dongle_detail = detail_label
    elif icon_name == "cable":
      self.usb_detail = detail_label
    elif icon_name == "battery":
      self.battery_value = title_label
      self.battery_status = detail_label

    layout.addWidget(icon, alignment=Qt.AlignmentFlag.AlignCenter)
    layout.addWidget(title_label)
    layout.addWidget(detail_label)

    return container

  def _draw_icon(
    self,
    name: str,
    size: int,
  ) -> QPixmap:
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(
      QPainter.RenderHint.Antialiasing
    )

    color = self.palette().color(
      self.palette().ColorRole.WindowText
    )

    pen = QPen(color, 1.8)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)

    if name == "usb":
      painter.drawLine(12, 20, 12, 5)
      painter.drawLine(12, 5, 9, 8)
      painter.drawLine(12, 5, 15, 8)
      painter.drawLine(12, 12, 6, 12)
      painter.drawLine(6, 12, 6, 16)
      painter.drawRect(4, 16, 4, 3)
      painter.drawLine(12, 12, 18, 12)
      painter.drawLine(18, 12, 18, 16)
      painter.drawEllipse(16, 16, 4, 4)

    elif name == "cable":
      path = QPainterPath()
      path.moveTo(5, 5)
      path.lineTo(5, 10)
      path.cubicTo(5, 17, 19, 7, 19, 14)
      path.lineTo(19, 19)
      painter.drawPath(path)
      painter.drawLine(3, 5, 7, 5)
      painter.drawLine(3, 3, 3, 7)
      painter.drawLine(17, 19, 21, 19)
      painter.drawLine(17, 17, 17, 21)

    elif name == "battery":
      painter.drawRoundedRect(
        QRectF(3, 7, 17, 11),
        2,
        2,
      )
      painter.drawRect(20, 10, 2, 5)
      painter.drawLine(7, 10, 7, 15)
      painter.drawLine(10, 10, 10, 15)
      painter.drawLine(13, 10, 13, 15)

    elif name == "game":
      painter.drawRoundedRect(
        QRectF(2, 7, 20, 12),
        5,
        5,
      )
      painter.drawLine(7, 10, 7, 16)
      painter.drawLine(4, 13, 10, 13)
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

    painter.end()

    return pixmap

  def _separator(self, margin_y: int = 0):
    line = QFrame()
    line.setFixedHeight(2)
    line.setStyleSheet(
      "background-color: #505050;"
    )

    container = QWidget()
    layout = QVBoxLayout(container)
    layout.setContentsMargins(0, margin_y, 0, margin_y)
    layout.setSpacing(0)
    layout.addWidget(line)

    return container

  def _section_title(self, text: str):
    label = QLabel(text)
    label.setStyleSheet("font-weight: 600;")
    return label

  def _add_combo(
    self,
    layout: QVBoxLayout,
    name: str | None,
    options: list[str],
  ) -> tuple[QWidget, QComboBox]:
    container = QWidget()
    row = QHBoxLayout(container)
    row.setContentsMargins(0, 0, 0, 0)

    combo = QComboBox()
    combo.addItems(options)

    if name is not None:
      row.addWidget(QLabel(name))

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
      self._show_panel()

    if hasattr(app, "paletteChanged"):
      app.paletteChanged.connect(self._update_icon)

  def _on_panel_resized(self):
    if self.panel.isVisible():
      self._position_panel()

  def update_device_state(self, device_name, state):
    self.panel.update_device_state(device_name, state)

    indicator = get_device_indicator(state)

    if indicator == self._indicator:
      return

    self._indicator = indicator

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

  def _on_tray_activated(self, reason):
    if reason in (
      QSystemTrayIcon.ActivationReason.Trigger,
      QSystemTrayIcon.ActivationReason.Context,
    ):
      self.toggle_panel()

  def toggle_panel(self):
    if self.panel.isVisible():
      self.panel.hide()
    else:
      self._show_panel()

  def _show_panel(self):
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


def main():
  app = QApplication(sys.argv)
  app.setApplicationName("ArctisTray")
  app.setQuitOnLastWindowClosed(False)

  if not QSystemTrayIcon.isSystemTrayAvailable():
    print("System tray is not available.")
    return 1

  controller = TrayController(app)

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

  try:
    return app.exec()
  finally:
    interrupt_timer.stop()
    signal.signal(signal.SIGINT, previous_handler)


if __name__ == "__main__":
  sys.exit(main())