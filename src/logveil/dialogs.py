from datetime import datetime
from pathlib import Path

from PyQt6.QtCore import QUrl
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFileDialog,
    QMessageBox,
    QPlainTextEdit,
    QRadioButton,
    QVBoxLayout,
)

from .controls import button, label, row
from .core import Result
from .files import export


def edit_masks(parent, masks: tuple[str, ...]) -> tuple[str, ...] | None:
    dialog = QDialog(parent)
    dialog.setWindowTitle("Свои фразы")
    dialog.setMinimumWidth(460)
    layout = QVBoxLayout(dialog)
    layout.setContentsMargins(24, 20, 24, 24)
    layout.setSpacing(16)
    layout.addWidget(label("Что ещё скрыть?", "title"))
    layout.addWidget(
        label(
            "Каждую фразу заменим на [hidden] с учётом регистра.\nДо 32 фраз, по одной на строку.",
            "muted",
        )
    )
    field = QPlainTextEdit("\n".join(masks))
    field.setPlaceholderText("Например, название отдела или номер заявки")
    layout.addWidget(field)
    actions = row()
    actions.addWidget(button("", "Очистить", field.clear, "ghost"))
    actions.addStretch()
    actions.addWidget(button("", "Отмена", dialog.reject))
    actions.addWidget(button("", "Применить", dialog.accept, "primary"))
    layout.addLayout(actions)
    if dialog.exec():
        return tuple(
            dict.fromkeys(line for line in field.toPlainText().splitlines() if line.strip())
        )
    return None


def export_dialog(parent, results: list[Result], selected: int):
    dialog = QDialog(parent)
    dialog.setWindowTitle("Экспорт")
    dialog.setMinimumWidth(460)
    layout = QVBoxLayout(dialog)
    layout.setContentsMargins(24, 22, 24, 24)
    layout.setSpacing(16)
    layout.addWidget(label("Сохранить результат", "title"))
    current = QRadioButton("Текущий файл")
    current.setChecked(True)
    layout.addWidget(current)
    all_files = QRadioButton(f"Все файлы ({len(results)})")
    if len(results) > 1:
        layout.addWidget(all_files)
    report = QCheckBox("Добавить отчёт о заменах (report.json)")
    report.setChecked(True)
    layout.addWidget(report)
    layout.addWidget(
        label(
            "В выбранной папке появится новая папка LogVeil.\n"
            "Файлы получат имена redacted-01, redacted-02 и т. д.\n"
            "В отчёте будут только счётчики замен.",
            "muted",
        )
    )
    actions = row()
    actions.addStretch()
    actions.addWidget(button("", "Отмена", dialog.reject))
    actions.addWidget(button("folder", "Выбрать папку", dialog.accept, "primary"))
    layout.addLayout(actions)
    if not dialog.exec():
        return
    directory = QFileDialog.getExistingDirectory(parent, "Куда сохранить результат?")
    if not directory:
        return
    target = Path(directory) / datetime.now().strftime("LogVeil-%Y%m%d-%H%M%S")
    chosen = results if all_files.isChecked() else [results[selected]]
    try:
        export(chosen, target, report.isChecked())
    except OSError as exc:
        QMessageBox.warning(parent, "Не удалось сохранить", str(exc))
        return
    message = QMessageBox(parent)
    message.setWindowTitle("Экспорт завершён")
    message.setText(f"Сохранено файлов: {len(chosen)}")
    message.setInformativeText(str(target))
    reveal = message.addButton("Открыть папку", QMessageBox.ButtonRole.ActionRole)
    message.addButton("Готово", QMessageBox.ButtonRole.AcceptRole)
    message.exec()
    if message.clickedButton() == reveal:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(target)))


def show_help(parent):
    QMessageBox.information(
        parent,
        "Как работает LogVeil",
        "Откройте файлы или перетащите их в окно. Первый импорт заменит примеры. "
        "Ctrl+V добавляет содержимое буфера как обычный текст.\n\n"
        "Можно открыть LOG, TXT, JSON, JSONL, NDJSON и CSV с заголовком. "
        "Кодировка UTF-8, до 4 МиБ на файл. В JSON меняются только строковые значения. "
        "В JSONL и NDJSON каждая непустая строка должна содержать одну запись JSON.\n\n"
        "Одинаковые значения получают одинаковые псевдонимы в пределах списка. "
        "Порядок файлов и выбранные правила влияют на нумерацию. "
        "Свои фразы и закрытые поля заменяются на [hidden].\n\n"
        "Счётчики относятся к текущему файлу. Клавиши F3 и Shift+F3 переключают выделения. "
        "Копируется и экспортируется полный результат, включая текст за пределами просмотра.\n\n"
        "Программа работает локально. Буфер обмена и папки могут синхронизироваться системой. "
        "Проверьте имена, адреса, IPv6 и другие данные вручную перед публикацией.",
    )
