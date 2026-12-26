from PyQt6.QtCore import QRectF, QSize, Qt
from PyQt6.QtGui import QColor, QPainter
from PyQt6.QtWidgets import (
    QAbstractButton,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .core import Document
from .icons import icon

ACCENT = "#b3f58b"
MUTED = "#9da6b2"


def label(text: str = "", style: str = "") -> QLabel:
    item = QLabel(text)
    item.setTextFormat(Qt.TextFormat.PlainText)
    item.setObjectName(style)
    return item


def symbol(name: str, color: str = MUTED, size: int = 18) -> QLabel:
    item = label()
    item.setPixmap(icon(name, color).pixmap(size, size))
    item.setFixedSize(size, size)
    return item


def button(name: str, title: str, action, style: str = "", tip: str = "") -> QPushButton:
    btn = QPushButton(title)
    btn.setObjectName(style or ("outline" if title else "icon"))
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    color = "#16210e" if style == "primary" else "#c6ccd4"
    if name:
        btn.setIcon(icon(name, color))
        btn.setIconSize(QSize(17, 17))
    if not title:
        btn.setFixedSize(28, 28)
    if tip:
        btn.setToolTip(tip)
    btn.setAccessibleName(title or tip)
    if action:
        btn.clicked.connect(action)
    return btn


def divider(vertical: bool = False) -> QFrame:
    line = QFrame()
    line.setObjectName("divider")
    if vertical:
        line.setFixedWidth(1)
    else:
        line.setFixedHeight(1)
    return line


def row(spacing: int = 8) -> QHBoxLayout:
    layout = QHBoxLayout()
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(spacing)
    return layout


class FileRow(QWidget):
    def __init__(self, document: Document, remove):
        super().__init__()
        suffix = document.suffix[1:]
        colors = {"log": "#a8df88", "json": "#bba6ff", "csv": "#7acdf2", "txt": "#f8c183"}
        badge = QFrame()
        badge.setFixedSize(34, 34)
        color = colors[suffix]
        badge.setStyleSheet(f"background: #18{color[1:]}; border-radius: 8px;")
        layout = row(12)
        layout.setContentsMargins(10, 0, 7, 0)
        image = symbol(suffix, color, 20)
        image.setParent(badge)
        image.move(7, 7)
        image.setStyleSheet("background: transparent")
        layout.addWidget(badge)
        details = QVBoxLayout()
        details.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        details.setSpacing(1)
        title = label(document.name, "fileName")
        title.setText(
            title.fontMetrics().elidedText(document.name, Qt.TextElideMode.ElideMiddle, 134)
        )
        title.setToolTip(document.name)
        details.addWidget(title)
        length = len(document.text.encode())
        size = f"{length} Б" if length < 1024 else f"{length / 1024:.1f} КБ"
        details.addWidget(label(f"{suffix.upper()}  ·  {size}", "small"))
        layout.addLayout(details, 1)
        self.close_button = button("close", "", remove, tip="Убрать из списка")
        self.close_button.setIconSize(QSize(14, 14))
        self.close_button.setFixedSize(22, 22)
        policy = self.close_button.sizePolicy()
        policy.setRetainSizeWhenHidden(True)
        self.close_button.setSizePolicy(policy)
        self.close_button.hide()
        layout.addWidget(self.close_button)
        self.setLayout(layout)

    def enterEvent(self, event):
        self.close_button.show()

    def leaveEvent(self, event):
        self.close_button.hide()


class RuleSwitch(QAbstractButton):
    def __init__(self, name: str, title: str, description: str):
        super().__init__()
        self.setToolTip(description)
        self.setAccessibleName(title)
        self.setCheckable(True)
        self.setChecked(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(34)
        self.setMaximumHeight(46)
        layout = row(11)
        layout.setContentsMargins(3, 0, 46, 0)
        layout.addWidget(symbol(name, "#aeb8c4", 17))
        layout.addWidget(label(title), 1)
        self.count = label("", "count")
        layout.addWidget(self.count)
        self.setLayout(layout)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        if self.underMouse() or self.hasFocus():
            painter.setBrush(QColor("#24282e"))
            painter.drawRoundedRect(QRectF(self.rect()), 6, 6)
        x, y = self.width() - 34, (self.height() - 18) / 2
        on = self.isChecked()
        painter.setBrush(QColor(ACCENT if on else "#464c55"))
        painter.drawRoundedRect(QRectF(x, y, 33, 18), 9, 9)
        painter.setBrush(QColor("#1a2917" if on else "#d6dae0"))
        painter.drawEllipse(QRectF(x + (18 if on else 3), y + 3, 12, 12))
