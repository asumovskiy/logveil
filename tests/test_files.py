import codecs
import json

import pytest

from logveil.cli import main
from logveil.core import InputError
from logveil.files import read_document


def test_export_has_no_raw_names_or_values_and_preserves_bom(tmp_path):
    source = tmp_path / "olga-private.LOG"
    original = codecs.BOM_UTF8 + b"user=olga\r\nuser=olga\r\n"
    source.write_bytes(original)
    target = tmp_path / "new"
    assert main([str(source), "-o", str(target), "--report"]) == 0
    assert source.read_bytes() == original
    assert (target / "redacted-01.log").read_bytes() == codecs.BOM_UTF8 + b"user=user_01\r\n" * 2
    report = (target / "report.json").read_text()
    assert "olga" not in report
    assert json.loads(report)["files"][0]["counts"] == {"user": 2}
    assert main([str(source), "-o", str(tmp_path)]) != 0
    assert source.read_bytes() == original


def test_validation_happens_before_writing_anything(tmp_path):
    (tmp_path / "ok.log").write_text("ip=1.2.3.4")
    bad = tmp_path / "bad.json"
    bad.write_text("{broken")
    target = tmp_path / "output"
    assert main([str(tmp_path / "ok.log"), str(bad), "-o", str(target)]) != 0
    assert not target.exists()


@pytest.mark.parametrize("bad_record", ['{"user":"alice"', "[NaN]", "{} {}"])
def test_malformed_json_line_rejects_entire_batch(tmp_path, capsys, bad_record):
    good = tmp_path / "good.log"
    good.write_text("user=alice")
    bad = tmp_path / "bad.ndjson"
    bad.write_bytes(f'{{"user":"alice"}}\r\n\r\n{bad_record}\n{{}}'.encode())
    target = tmp_path / "output"
    assert main([str(good), str(bad), "-o", str(target)]) == 1
    error = capsys.readouterr().err
    assert "line 3" in error and "alice" not in error
    assert not target.exists()


def test_jsonl_preserves_bom_line_endings_and_repeated_records(tmp_path):
    source = tmp_path / "logs.JSONL"
    source.write_bytes(codecs.BOM_UTF8 + b'{"user":{"name":"lea"}}\r\n' * 2)
    target = tmp_path / "out"
    assert main([str(source), "-o", str(target), "--report"]) == 0
    data = (target / "redacted-01.jsonl").read_bytes()
    assert data == codecs.BOM_UTF8 + b'{"user":{"name":"user_01"}}\r\n' * 2
    assert json.loads((target / "report.json").read_bytes())["files"][0]["counts"] == {"user": 2}


@pytest.mark.parametrize("data", [b"\x81", b"abc\x00xyz"])
def test_refuse_binary_or_unknown_encoding(tmp_path, data):
    file = tmp_path / "data.txt"
    file.write_bytes(data)
    with pytest.raises(InputError):
        read_document(file)
