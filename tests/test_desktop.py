import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PyQt6")
from PyQt6.QtCore import Qt, QTimer  # noqa: E402
from PyQt6.QtTest import QTest  # noqa: E402
from PyQt6.QtWidgets import (  # noqa: E402
    QApplication,
    QFileDialog,
    QMessageBox,
    QRadioButton,
)

from logveil.desktop import Window, configure  # noqa: E402


def settle(window):
    for _ in range(200):
        QTest.qWait(5)
        if not window.worker:
            return
    pytest.fail("Processing did not finish")


@pytest.fixture(scope="module")
def app():
    instance = QApplication.instance() or QApplication([])
    configure(instance)
    return instance


@pytest.fixture
def window(app):
    widget = Window()
    widget.show()
    settle(widget)
    yield widget
    widget.close()


def test_demo_switches_navigation_and_reset(window):
    assert window.demo and window.files.count() == 3
    assert window.results[0].total == 13
    QTest.mouseClick(window.rules["user"], Qt.MouseButton.LeftButton)
    settle(window)
    assert window.results[0].total == 10
    assert "user=vera" in window.panes[1].toPlainText()
    window.files.setCurrentRow(1)
    assert '"user": "vera"' in window.panes[1].toPlainText()
    window.reset_rules()
    settle(window)
    window.navigate(1)
    assert [p.textCursor().selectedText() for p in window.panes] == ["vera", "user_01"]
    window.files.itemWidget(window.files.item(0)).close_button.click()
    settle(window)
    assert window.files.currentRow() == 0 and window.title.text() == "session.json"


def test_file_shortcut_only_removes_from_list(window, tmp_path):
    source = tmp_path / "original.log"
    source.write_bytes(b"user=vera")
    window.add_files([source])
    settle(window)
    window.files.setFocus()
    QTest.keyClick(window.files, Qt.Key.Key_Delete)
    settle(window)
    assert window.empty.isVisible()
    assert source.read_bytes() == b"user=vera"


def test_import_utf16_positions_and_clear(window, tmp_path):
    path = tmp_path / "events.log"
    path.write_bytes("💾\r\nпроверка user=дима".encode())
    window.add_files([path])
    settle(window)
    assert not window.demo and window.files.count() == 1
    window.navigate(-1)
    assert [p.textCursor().selectedText() for p in window.panes] == ["дима", "user_01"]
    window.apply_rules(masks=("проверка",))
    settle(window)
    assert "[hidden]" in window.panes[1].toPlainText()
    window.clear()
    settle(window)
    assert not window.save_button.isEnabled() and window.empty.isVisible()
    assert window.masks == ()
    assert all(not p.toPlainText() for p in window.panes)


@pytest.mark.parametrize("suffix", ["jsonl", "ndjson"])
def test_json_lines_navigation(window, tmp_path, suffix):
    path = tmp_path / f"events.{suffix}"
    path.write_bytes('{"id":"📄"}\r\n{"host":{"name":"пк-01"}}'.encode())
    window.add_files([path])
    settle(window)
    assert window.files.count() == 1
    assert window.title.text() == path.name
    window.navigate(1)
    assert [p.textCursor().selectedText() for p in window.panes] == ["пк-01", "host_01"]


def test_bad_file_preserves_previous_preview(window, tmp_path: Path, monkeypatch):
    warnings = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: warnings.append(args[-1]))
    path = tmp_path / "invalid.json"
    path.write_text('{"id":')
    window.add_files([path])
    settle(window)
    assert warnings and window.demo
    assert window.files.count() == 3 and window.results[0].total == 13
    assert window.save_button.isEnabled()


def test_desktop_export_all_files(window, tmp_path, monkeypatch):
    def select_all():
        dialog = QApplication.activeModalWidget()
        dialog.findChildren(QRadioButton)[1].click()
        dialog.accept()

    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *args: str(tmp_path))
    monkeypatch.setattr(QMessageBox, "exec", lambda self: 0)
    QTimer.singleShot(0, select_all)
    window.save_button.click()
    (folder,) = tmp_path.iterdir()
    assert sorted(file.name for file in folder.iterdir()) == [
        "redacted-01.log",
        "redacted-02.json",
        "redacted-03.csv",
        "report.json",
    ]
    for file in folder.iterdir():
        assert "vera" not in file.read_text(encoding="utf-8")
