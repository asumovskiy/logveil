import csv
import io
import json
import re
from collections.abc import Iterator
from dataclasses import dataclass


class InputError(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class Field:
    start: int
    end: int
    value: str
    key: str = ""


_JSON_TOKEN = re.compile(r'"[^"\\]*(?:\\.[^"\\]*)*"(?:\s*:)?|[{}\[\]]|[^\s"{}\[\],:]+')


def _invalid_constant(value: str) -> None:
    raise InputError("Invalid JSON number")


def json_fields(text: str) -> Iterator[Field]:
    # Validate once, then edit string contents in place to preserve numbers and formatting.
    try:
        json.loads(text, parse_constant=_invalid_constant)
    except (ValueError, RecursionError) as exc:
        raise InputError("Invalid JSON or too many levels of nesting") from exc
    key = ""
    containers = [""]
    for match in _JSON_TOKEN.finditer(text):
        token = match[0]
        if token in ("[", "{"):
            containers.append((key or containers[-1]) if token == "[" else "")
        elif token in ("]", "}"):
            containers.pop()
        elif token.startswith('"'):
            if token.endswith(":"):
                key = json.loads(token[:-1]).lower()
                continue
            yield Field(
                match.start() + 1, match.end() - 1, json.loads(token), key or containers[-1]
            )
        key = ""


def csv_fields(text: str) -> Iterator[Field]:
    if not text:
        return
    first = text.partition("\n")[0]
    try:
        delimiter = csv.Sniffer().sniff(first, delimiters=",;\t").delimiter
    except csv.Error:
        delimiter = ","
    rows = csv.reader(io.StringIO(text, newline=""), delimiter=delimiter, strict=True)
    header = None
    pos = 0
    try:
        for row in rows:
            if row and header is not None and len(row) != len(header):
                raise InputError(f"Unexpected column count on CSV line {rows.line_num}")
            for column, value in enumerate(row):
                quoted = text.startswith('"', pos)
                start = pos + int(quoted)
                end = start + len(value) + (value.count('"') if quoted else 0)
                if header is not None:
                    yield Field(start, end, value, header[column])
                pos = end + int(quoted)
                if column + 1 < len(row):
                    pos += 1
            if header is None and row:
                header = [key.strip().lower() for key in row]
            pos += 2 if text.startswith("\r\n", pos) else 1
    except csv.Error as exc:
        raise InputError(f"Invalid CSV on line {rows.line_num}") from exc


def fields(text: str, suffix: str) -> Iterator[Field]:
    if suffix == ".json":
        yield from json_fields(text)
    elif suffix == ".csv":
        yield from csv_fields(text)
    else:
        yield Field(0, len(text), text)
