from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QFont, QPainter, QTextCursor
from PyQt6.QtWidgets import QPlainTextEdit, QTextEdit, QWidget

LIMIT = 96_000


class LineNumbers(QWidget):
    def paintEvent(self, event):
        editor = self.parentWidget()
        painter = QPainter(self)
        painter.setFont(editor.font())
        painter.setPen(QColor("#747e8b"))
        block = editor.firstVisibleBlock()
        while block.isValid():
            top = editor.blockBoundingGeometry(block).translated(editor.contentOffset()).top()
            if top > event.rect().bottom():
                break
            painter.drawText(
                0,
                round(top),
                self.width() - 15,
                editor.fontMetrics().height(),
                Qt.AlignmentFlag.AlignRight,
                str(block.blockNumber() + 1),
            )
            block = block.next()


class Preview(QPlainTextEdit):
    def __init__(self, foreground: str, background: str):
        super().__init__()
        self.foreground, self.background = QColor(foreground), QColor(background)
        self.setObjectName("preview")
        self.setReadOnly(True)
        self.setAcceptDrops(False)
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.setCenterOnScroll(False)
        self.setUndoRedoEnabled(False)
        font = QFont("Cascadia Mono")
        font.setStyleHint(QFont.StyleHint.Monospace)
        font.setPixelSize(16)
        self.setFont(font)
        self.setTabStopDistance(self.fontMetrics().horizontalAdvance(" ") * 4)
        self.document().setDocumentMargin(0)
        self.gutter = LineNumbers(self)
        self.updateRequest.connect(lambda: self.gutter.update())
        self.blockCountChanged.connect(self._size_gutter)
        self._size_gutter()
        self.marks = []

    def _size_gutter(self):
        digits = max(2, len(str(self.blockCount())))
        width = 28 + digits * self.fontMetrics().horizontalAdvance("0")
        self.setViewportMargins(width, 0, 0, 0)
        self.gutter.setGeometry(0, 0, width, self.viewport().height())

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._size_gutter()

    def show_text(self, text: str, spans: list[tuple[int, int]]):
        preview = text[:LIMIT]
        if preview.endswith("\n"):
            preview = preview.removesuffix("\n").removesuffix("\r")
        self.setPlainText(preview)
        self.marks = []
        # Qt cursor offsets are UTF-16 units, with one unit per line break.
        last = offset = 0
        for start, end in spans:
            if end > LIMIT:
                break
            mark = QTextEdit.ExtraSelection()
            mark.cursor = QTextCursor(self.document())
            for pos, mode in (
                (start, QTextCursor.MoveMode.MoveAnchor),
                (end, QTextCursor.MoveMode.KeepAnchor),
            ):
                piece = text[last:pos].replace("\r\n", "\n")
                offset += len(piece.encode("utf-16-le")) // 2
                last = pos
                mark.cursor.setPosition(offset, mode)
            mark.format.setForeground(self.foreground)
            mark.format.setBackground(self.background)
            self.marks.append(mark)
        self.setExtraSelections(self.marks)
        self.horizontalScrollBar().setValue(0)
        self.verticalScrollBar().setValue(0)

    def jump(self, index: int):
        if index < len(self.marks):
            self.setTextCursor(self.marks[index].cursor)
            self.centerCursor()
