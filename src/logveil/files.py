import codecs
import json
from collections.abc import Sequence
from pathlib import Path

from .core import MAX_BYTES, Document, InputError, Result


def read_document(path: Path) -> Document:
    if not path.is_file():
        raise InputError("Select a regular file")
    with path.open("rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise InputError("File exceeds 4 MiB")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise InputError("Invalid UTF-8 text") from exc
    return Document(path.name, text, data.startswith(codecs.BOM_UTF8))


def export(results: Sequence[Result], target: Path, report: bool = False) -> None:
    if not results:
        raise InputError("Select at least one file")
    target.mkdir(mode=0o700)
    created = []

    def save(name: str, data: bytes):
        path = target / name
        with path.open("xb") as stream:
            created.append(path)
            stream.write(data)

    try:
        rows = []
        for number, result in enumerate(results, start=1):
            name = f"redacted-{number:02}{result.source.suffix}"
            encoding = "utf-8-sig" if result.source.bom else "utf-8"
            save(name, result.text.encode(encoding))
            rows.append({"file": name, "counts": result.counts, "total": result.total})
        if report:
            save("report.json", (json.dumps({"files": rows}, indent=2) + "\n").encode())
    except OSError:
        for path in created:
            path.unlink(missing_ok=True)
        target.rmdir()
        raise
