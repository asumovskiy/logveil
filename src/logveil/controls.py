from PyQt6.QtCore import QSize, Qt
from PyQt6.QtWidgets import (
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QWidget,
)

from .core import Document
from .icons import icon

ACCENT = "#a5d4b9"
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
    color = "#ffffff" if style == "primary" else "#c6ccd4"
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
        kind = "json" if suffix in ("jsonl", "ndjson") else suffix
        layout = row(9)
        layout.setContentsMargins(12, 0, 5, 0)
        layout.addWidget(symbol(kind, size=16))
        title = label(document.name, "fileName")
        title.setText(
            title.fontMetrics().elidedText(document.name, Qt.TextElideMode.ElideMiddle, 119)
        )
        title.setToolTip(document.name)
        layout.addWidget(title, 1)
        length = len(document.text.encode())
        size = f"{length} Б" if length < 1024 else f"{length / 1024:.1f} КБ"
        layout.addWidget(label(size, "small"))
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


class RuleCheck(QCheckBox):
    def __init__(self, title: str, description: str):
        super().__init__(title)
        self.setToolTip(description)
        self.setChecked(True)
        self.setMinimumHeight(30)
        layout = row()
        layout.setContentsMargins(0, 0, 6, 0)
        layout.addStretch()
        self.count = label("", "count")
        self.count.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        layout.addWidget(self.count)
        self.setLayout(layout)

    def hitButton(self, position):
        return self.rect().contains(position)
