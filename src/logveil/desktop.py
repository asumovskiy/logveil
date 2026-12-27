import sys
from functools import partial
from pathlib import Path

from PyQt6.QtCore import QSize, Qt, QThread, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QPalette, QShortcut
from PyQt6.QtWidgets import (
    QApplication,
    QFileDialog,
    QFrame,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QVBoxLayout,
    QWidget,
)

from .controls import ACCENT, FileRow, RuleCheck, button, divider, label, row, symbol
from .core import RULES, Batch, Document, InputError, Result
from .dialogs import edit_masks, export_dialog, show_help
from .files import read_document
from .icons import ASSETS, icon
from .preview import LIMIT, Preview

RULE_INFO = {
    "email": ("Электронная почта", "Адреса вида name@example.org"),
    "ip": ("IP-адреса", "Адреса IPv4, без номера порта"),
    "phone": ("Телефоны", "Международные номера с плюсом, от 10 до 15 цифр"),
    "user": ("Пользователи", "user, user.name, username, login, account, actor, Пользователь"),
    "host": ("Имена хостов", "host, host.name, hostname, machine, device, Компьютер"),
    "private": ("Закрытые поля", "Поля password, passwd, token, api_key, secret и access_token"),
}
MAX_FILES = 24
MAX_BATCH = 16 * 1024 * 1024


def plural(n: int, forms: tuple[str, str, str]) -> str:
    if 11 <= n % 100 <= 14:
        return forms[2]
    if n % 10 == 1:
        return forms[0]
    return forms[1] if 2 <= n % 10 <= 4 else forms[2]


class Processor(QThread):
    failed = pyqtSignal(str)

    def __init__(self, documents: list[Document], enabled: set[str], masks: tuple[str, ...]):
        super().__init__()
        self.documents = documents
        self.enabled = enabled
        self.masks = masks
        self.results: list[Result] = []

    def run(self):
        try:
            batch = Batch(self.enabled, self.masks)
            self.results = [batch.process(doc) for doc in self.documents]
        except InputError as exc:
            self.failed.emit(str(exc))
        except Exception:
            self.failed.emit("Не удалось обработать данные. Проверьте формат файлов.")


class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("LogVeil")
        self.setWindowIcon(icon("logo"))
        self.setMinimumSize(1050, 690)
        screen = QApplication.primaryScreen().availableGeometry()
        self.resize(min(1420, screen.width() - 60), min(892, screen.height() - 90))
        self.setAcceptDrops(True)
        self.results: list[Result] = []
        self.demo = False
        self.worker = None
        self.masks = ()
        self.enabled = set(RULES)
        self.match = -1
        self.rules = {}
        self.panes = []
        self.copy_timer = QTimer(singleShot=True, interval=1600)
        self.copy_timer.timeout.connect(self._reset_copy)
        body = QWidget()
        self.setCentralWidget(body)
        base = QVBoxLayout(body)
        base.setContentsMargins(0, 0, 0, 0)
        base.setSpacing(0)
        base.addWidget(self._toolbar())
        base.addWidget(divider())
        content = row(0)
        content.addWidget(self._sidebar())
        content.addWidget(divider(True))
        content.addWidget(self._workspace(), 1)
        base.addLayout(content, 1)
        self._shortcuts()
        self.load_demo()

    def _shortcuts(self):
        for keys, action in {
            "Ctrl+O": self.open_files,
            "Ctrl+V": self.paste,
            "Ctrl+Shift+S": self.save,
            "F3": partial(self.navigate, 1),
            "Shift+F3": partial(self.navigate, -1),
            "F1": partial(show_help, self),
        }.items():
            shortcut = QShortcut(keys, self)
            shortcut.activated.connect(action)

    def _toolbar(self):
        bar = QFrame()
        bar.setObjectName("toolbar")
        bar.setFixedHeight(46)
        layout = row(4)
        layout.setContentsMargins(14, 0, 12, 0)
        layout.addWidget(symbol("logo", size=23))
        layout.addWidget(label("LogVeil", "brand"))
        layout.addSpacing(12)
        line = divider(True)
        line.setFixedHeight(20)
        layout.addWidget(line)
        layout.addSpacing(4)
        layout.addWidget(button("folder", "Открыть файлы", self.open_files, "ghost", "Ctrl+O"))
        layout.addWidget(button("clipboard", "Вставить", self.paste, "ghost", "Ctrl+V"))
        self.save_button = button("export", "Экспорт…", self.save, "ghost", "Ctrl+Shift+S")
        layout.addWidget(self.save_button)
        layout.addStretch()
        layout.addWidget(button("help", "Справка", lambda: show_help(self), "ghost", "F1"))
        bar.setLayout(layout)
        return bar

    def _sidebar(self):
        panel = QFrame()
        panel.setObjectName("sidebar")
        panel.setFixedWidth(265)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 12)
        layout.setSpacing(0)
        head = row()
        head.setContentsMargins(15, 7, 9, 7)
        head.addWidget(label("Файлы", "section"))
        self.file_count = label("", "count")
        head.addWidget(self.file_count)
        head.addStretch()
        head.addWidget(button("plus", "", self.open_files, tip="Добавить файлы"))
        options = button("more", "", None, tip="Действия со списком")
        menu = QMenu(options)
        menu.addAction("Загрузить пример", self.load_demo)
        menu.addAction("Очистить список", self.clear)
        options.setMenu(menu)
        head.addWidget(options)
        layout.addLayout(head)
        layout.addWidget(divider())
        self.files = QListWidget()
        self.files.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.files.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
        self.files.setMinimumHeight(70)
        self.files.setAcceptDrops(False)
        self.files.setAccessibleName("Открытые файлы")
        remove = QShortcut("Delete", self.files)
        remove.setContext(Qt.ShortcutContext.WidgetShortcut)
        remove.activated.connect(self.remove_selected)
        self.files.currentRowChanged.connect(self.display)
        layout.addWidget(self.files, 1)
        layout.addSpacing(14)
        layout.addWidget(divider())
        head = row()
        head.setContentsMargins(15, 7, 9, 7)
        head.addWidget(label("Правила замены", "section"))
        head.addStretch()
        head.addWidget(button("reset", "", self.reset_rules, tip="Вернуть исходные правила"))
        layout.addLayout(head)
        switches = QVBoxLayout()
        switches.setContentsMargins(15, 0, 12, 0)
        switches.setSpacing(2)
        for name, (title, hint) in RULE_INFO.items():
            switch = RuleCheck(title, hint)
            switch.clicked.connect(self.apply_rules)
            self.rules[name] = switch
            switches.addWidget(switch)
        layout.addLayout(switches)
        layout.addSpacing(14)
        self.mask_button = button("plus", "Свои фразы", self.change_masks, "masks")
        actions = row()
        actions.setContentsMargins(15, 0, 15, 0)
        actions.addWidget(self.mask_button)
        layout.addLayout(actions)
        return panel

    def _pane(self, original: bool):
        panel = QFrame()
        panel.setObjectName("pane")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        head = row(10)
        head.setContentsMargins(14, 0, 8, 0)
        title = "Исходный текст" if original else "После замены"
        head.addWidget(label(title, "original" if original else "result"))
        head.addStretch()
        if original:
            self.lines = label("", "muted")
            head.addWidget(self.lines)
            head.addSpacing(6)
        else:
            self.copy_button = button("copy", "Копировать", self.copy, "copy")
            head.addWidget(self.copy_button)
        header = QWidget()
        header.setFixedHeight(36)
        header.setLayout(head)
        layout.addWidget(header)
        layout.addWidget(divider())
        colors = ("#ffcebc", "#583c38") if original else ("#c0ecd0", "#284939")
        view = Preview(*colors)
        view.setAccessibleName(title)
        self.panes.append(view)
        area = row(0)
        area.setContentsMargins(0, 9, 0, 0)
        area.addWidget(view)
        layout.addLayout(area, 1)
        return panel

    def _workspace(self):
        panel = QFrame()
        base = QVBoxLayout(panel)
        base.setContentsMargins(0, 0, 0, 0)
        base.setSpacing(0)
        header = row(10)
        header.setContentsMargins(14, 7, 8, 7)
        self.title = label("", "title")
        header.addWidget(self.title)
        self.sample = label("Учебный файл", "sample")
        header.addWidget(self.sample)
        header.addStretch()
        self.stats = label("", "stats")
        header.addWidget(self.stats)
        self.previous = button("up", "", lambda: self.navigate(-1), tip="Назад (Shift+F3)")
        self.next = button("down", "", lambda: self.navigate(1), tip="Далее (F3)")
        header.addWidget(self.previous)
        header.addWidget(self.next)
        base.addLayout(header)
        base.addWidget(divider())
        self.empty = QWidget()
        layout = QVBoxLayout(self.empty)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(label("Перетащите файлы в окно", "title"))
        layout.addWidget(label("LOG, TXT, JSON, JSONL, NDJSON и CSV в UTF-8 до 4 МиБ", "muted"))
        layout.addSpacing(16)
        layout.addWidget(button("folder", "Открыть файлы", self.open_files))
        layout.addWidget(button("", "Загрузить пример", self.load_demo, "ghost"))
        base.addWidget(self.empty, 1)
        self.compare = QWidget()
        columns = row(0)
        columns.addWidget(self._pane(True), 1)
        columns.addWidget(divider(True))
        columns.addWidget(self._pane(False), 1)
        self.compare.setLayout(columns)
        for pane, other in (self.panes, self.panes[::-1]):
            pane.verticalScrollBar().valueChanged.connect(other.verticalScrollBar().setValue)
        base.addWidget(self.compare, 1)
        base.addWidget(divider())
        footer = row(8)
        footer.setContentsMargins(14, 5, 14, 5)
        footer.addWidget(symbol("info", size=15))
        self.notice = label("", "muted")
        footer.addWidget(self.notice)
        footer.addStretch()
        self.encoding = label("UTF-8", "small")
        footer.addWidget(self.encoding)
        base.addLayout(footer)
        return panel

    def _short_notice(self):
        self.notice.setText("Перед отправкой проверьте, не осталось ли личных данных.")

    def load_demo(self):
        docs = [
            read_document(ASSETS / "samples" / name)
            for name in ("gateway.log", "session.json", "team.csv")
        ]
        self._process(docs, 0, demo=True, enabled=set(RULES), masks=())

    def clear(self):
        self._process([], -1, masks=(), enabled=set(RULES))

    def open_files(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, "Открыть файлы", "", "Данные (*.log *.txt *.json *.jsonl *.ndjson *.csv)"
        )
        if paths:
            self.add_files([Path(path) for path in paths])

    def add_files(self, paths: list[Path]):
        if len(paths) > MAX_FILES:
            QMessageBox.warning(
                self, "Слишком много файлов", "За один раз можно открыть до 24 файлов."
            )
            return
        try:
            docs = [read_document(path) for path in paths]
        except (InputError, OSError) as exc:
            QMessageBox.warning(self, "Не удалось прочитать файл", str(exc))
            return
        self._append(docs)

    def paste(self):
        text = QApplication.clipboard().text()
        if not text:
            QMessageBox.information(self, "Вставить", "В буфере обмена нет текста.")
            return
        n = 1 if self.demo else len(self.results) + 1
        try:
            self._append([Document(f"clipboard-{n:02}.txt", text)])
        except InputError as exc:
            QMessageBox.warning(self, "Ошибка вставки", str(exc))

    def _append(self, docs: list[Document]):
        previous = [] if self.demo else [result.source for result in self.results]
        self._process(previous + docs, len(previous))

    def remove_selected(self):
        index = self.files.currentRow()
        if index >= 0 and not self.worker:
            self.remove(index)

    def remove(self, index: int):
        docs = [result.source for result in self.results]
        del docs[index]
        current = self.files.currentRow()
        selected = min(current - int(index < current), len(docs) - 1)
        if docs:
            self._process(docs, selected, self.demo)
        else:
            self.clear()

    def reset_rules(self):
        self.apply_rules(enabled=set(RULES), masks=())

    def change_masks(self):
        masks = edit_masks(self, self.masks)
        if masks is not None:
            self.apply_rules(masks=masks)

    def apply_rules(self, checked=False, *, enabled=None, masks=None):
        if enabled is None:
            enabled = {name for name, switch in self.rules.items() if switch.isChecked()}
        docs = [result.source for result in self.results]
        self._process(docs, self.files.currentRow(), self.demo, enabled, masks)

    def _process(self, docs, index, demo=False, enabled=None, masks=None):
        if self.worker:
            return
        if len(docs) > MAX_FILES or sum(len(doc.text.encode()) for doc in docs) > MAX_BATCH:
            QMessageBox.warning(self, "Слишком много данных", "Лимит: 24 файла, до 16 МБ суммарно.")
            return
        self.centralWidget().setEnabled(False)
        self.notice.setText("Обработка…")
        self.worker = Processor(
            docs,
            self.enabled if enabled is None else enabled,
            self.masks if masks is None else masks,
        )
        self.error = ""
        self.worker.failed.connect(self._failed)
        self.worker.finished.connect(partial(self._finished, index, demo))
        self.worker.start()

    def _failed(self, error):
        self.error = error

    def _finished(self, index, demo):
        job = self.worker
        self.worker = None
        job.deleteLater()
        self.centralWidget().setEnabled(True)
        if not self.error:
            self.enabled, self.masks, self.demo = job.enabled, job.masks, demo
            self.results = job.results
            self.files.blockSignals(True)
            self.files.clear()
            for n, result in enumerate(self.results):
                item = QListWidgetItem(self.files)
                item.setSizeHint(QSize(0, 36))
                item.setData(Qt.ItemDataRole.AccessibleTextRole, result.source.name)
                self.files.setItemWidget(item, FileRow(result.source, partial(self.remove, n)))
            self.files.setCurrentRow(index)
            self.files.blockSignals(False)
        for name, switch in self.rules.items():
            switch.setChecked(name in self.enabled)
        self.file_count.setText(str(len(self.results)))
        self.display(self.files.currentRow())
        if self.error:
            QMessageBox.warning(self, "Ошибка обработки", self.error)

    def display(self, index):
        self._reset_copy()
        self.match = -1
        exists = index >= 0
        self.save_button.setEnabled(exists)
        self.empty.setVisible(not exists)
        self.compare.setVisible(exists)
        self.sample.setVisible(exists and self.demo)
        self.encoding.setVisible(exists)
        result = self.results[index] if exists else None
        for name, switch in self.rules.items():
            switch.count.setText(str(result.counts[name]) if result else "")
        count = f" ({len(self.masks)})" if self.masks else ""
        self.mask_button.setText(f"Свои фразы{count}")
        for btn in (self.previous, self.next):
            btn.setEnabled(bool(result and result.before))
            btn.setVisible(exists)
        self._short_notice()
        if not result:
            self.title.setText("")
            self.stats.setText("")
            for pane in self.panes:
                pane.show_text("", [])
            return
        doc = result.source
        self.title.setText(
            self.title.fontMetrics().elidedText(doc.name, Qt.TextElideMode.ElideMiddle, 340)
        )
        self.title.setToolTip(doc.name)
        self.encoding.setText("UTF-8 BOM" if doc.bom else "UTF-8")
        n = len(doc.text.splitlines())
        self.lines.setText(f"{n} {plural(n, ('строка', 'строки', 'строк'))}")
        total = result.total
        self.stats.setText(f"{total} {plural(total, ('замена', 'замены', 'замен'))}")
        self.panes[0].show_text(doc.text, result.before)
        self.panes[1].show_text(result.text, result.after)
        if max(len(doc.text), len(result.text)) > LIMIT or total > len(result.before):
            self.notice.setText(
                "Просмотр ограничен. В экспорт попадёт весь текст, проверьте его вручную."
            )
        if not self.enabled and not self.masks:
            self.notice.setText("Все правила выключены. В результате останутся исходные данные.")

    def navigate(self, step: int):
        count = min(len(pane.marks) for pane in self.panes)
        if not count:
            return
        if self.match == -1:
            self.match = 0 if step > 0 else count - 1
        else:
            self.match = (self.match + step) % count
        for pane in self.panes:
            pane.jump(self.match)
        self.stats.setText(f"Выделение {self.match + 1} из {count}")

    def copy(self):
        result = self.results[self.files.currentRow()]
        QApplication.clipboard().setText(result.text)
        self.copy_button.setIcon(icon("check", ACCENT))
        self.copy_button.setText("Скопировано")
        self.copy_timer.start()

    def _reset_copy(self):
        self.copy_timer.stop()
        self.copy_button.setText("Копировать")
        self.copy_button.setIcon(icon("copy"))

    def save(self):
        if self.results and not self.worker:
            export_dialog(self, self.results, self.files.currentRow())

    def dragEnterEvent(self, event):
        urls = event.mimeData().urls()
        if not self.worker and urls and all(url.isLocalFile() for url in urls):
            event.acceptProposedAction()

    def dropEvent(self, event):
        self.add_files([Path(url.toLocalFile()) for url in event.mimeData().urls()])
        event.acceptProposedAction()

    def closeEvent(self, event):
        if self.worker:
            self.worker.wait()
        super().closeEvent(event)


def configure(app: QApplication):
    app.setApplicationName("LogVeil")
    app.setStyle("Fusion")
    palette = app.palette()
    for role, value in {
        "Window": "#202328",
        "WindowText": "#ecedf1",
        "Text": "#ecedf1",
        "Base": "#16191d",
        "Button": "#22262b",
        "ButtonText": "#eeeeee",
        "Highlight": "#436787",
        "HighlightedText": "#ffffff",
        "PlaceholderText": "#919aa6",
    }.items():
        palette.setColor(getattr(QPalette.ColorRole, role), QColor(value))
    app.setPalette(palette)
    app.setStyleSheet((ASSETS / "theme.qss").read_text(encoding="utf-8"))


def main():
    app = QApplication(sys.argv)
    configure(app)
    window = Window()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
