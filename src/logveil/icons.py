from functools import lru_cache
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon, QPainter, QPixmap
from PyQt6.QtSvg import QSvgRenderer

ASSETS = Path(__file__).parent

_PATHS = {
    "folder": "M3 17V6a2 2 0 0 1 2-2h5l2 3h7a2 2 0 0 1 2 2v1M3 20l3-9h16l-3 9Z",
    "clipboard": "M9 5H6a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7a2 2 0 0 0-2-2h-3M9 3h6v4H9ZM8 12h8M8 16h6",
    "export": "M12 3v12m-5-5 5 5 5-5M4 15v4a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4",
    "copy": "M9 9h11v12H9zM15 5V3H4v12h2",
    "plus": "M12 5v14M5 12h14",
    "close": "M6 6l12 12M18 6 6 18",
    "up": "m6 15 6-6 6 6",
    "down": "m6 9 6 6 6-6",
    "reset": "M3 5v6h6M3 11a9 9 0 1 1 2 7",
    "more": "M5 12h.1m6.9 0h.1m6.9 0h.1",
    "log": "m4 6 6 6-6 6m9-1h7",
    "json": "M9 3H7q-2 0-2 2v4q0 3-3 3 3 0 3 3v4q0 2 2 2h2M15 3h2q2 0 2 2v4q0 3 3 3-3 0-3 3v4q0 2-2 2h-2",
    "csv": "M3 4h18v16H3zM3 9h18M3 14.5h18M9 9v11",
    "txt": "M5 3h10l4 4v14H5ZM9 11h6m-6 4h6",
    "info": "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0ZM12 11v5m0-9v.3",
    "help": "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0ZM9 9a3 3 0 1 1 4 2.8q-1 .4-1 1.7m0 3v.2",
    "check": "M4 12l5 5L20 6",
}


@lru_cache(maxsize=96)
def icon(name: str, color: str = "#c4cbd2") -> QIcon:
    if name == "logo":
        return QIcon(str(ASSETS / "logo.svg"))
    width = 3.4 if name == "more" else 1.7
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path fill="none" '
        f'stroke="{color}" stroke-width="{width}" stroke-linejoin="round" '
        f'stroke-linecap="round" d="{_PATHS[name]}"/></svg>'
    )
    pixels = QPixmap(64, 64)
    pixels.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixels)
    QSvgRenderer(svg.encode()).render(painter)
    painter.end()
    return QIcon(pixels)
