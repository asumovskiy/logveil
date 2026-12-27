import json
import re
from collections import Counter
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from ipaddress import IPv4Address
from pathlib import Path

from .formats import JSON_SUFFIXES, InputError, fields

RULES = frozenset({"email", "ip", "phone", "user", "host", "private"})
MAX_BYTES = 4 * 1024 * 1024
MAX_MATCHES = 50_000
PREVIEW_MATCHES = 500
SUFFIXES = {*JSON_SUFFIXES, ".csv", ".log", ".txt"}

_KEYS = {
    "user": ("user", "username", "login", "account", "actor", "user.name", "пользователь"),
    "host": ("host", "hostname", "machine", "device", "host.name", "компьютер"),
    "private": ("password", "passwd", "token", "api_key", "secret", "access_token"),
}
_BY_KEY = {key: rule for rule, keys in _KEYS.items() for key in keys}
_ASSIGNMENT = re.compile(
    r"""\b(?P<key>""" + "|".join(map(re.escape, _BY_KEY)) + r""")\b["']?[ \t]*[=:][ \t]*"""
    r"""(?:"((?:\\.|[^"\\\r\n])+)"|'((?:\\.|[^'\\\r\n])+)'|([^\s,;\]}'"]+))""",
    re.IGNORECASE,
)
_EMAIL = re.compile(r"(?<![\w.+-])[\w.%+-]{1,64}@[\w-]+(?:\.[\w-]+)+\b")
_IP = re.compile(r"(?<![\w.])(?:[0-9]{1,3}\.){3}[0-9]{1,3}(?!\w|\.\d)")
_PHONE = re.compile(r"(?<!\w)\+\d(?:[ ()-]{0,3}\d){9,14}(?!\d)")


@dataclass(frozen=True, slots=True)
class Document:
    name: str
    text: str
    bom: bool = False

    def __post_init__(self):
        if self.suffix not in SUFFIXES:
            raise InputError("Expected a .txt, .log, .json, .jsonl, .ndjson or .csv file")
        if "\x00" in self.text or len(self.text.encode()) > MAX_BYTES:
            raise InputError("Expected UTF-8 text up to 4 MiB")

    @property
    def suffix(self) -> str:
        return Path(self.name).suffix.lower()


@dataclass(slots=True)
class Result:
    source: Document
    text: str
    counts: Counter[str]
    before: list[tuple[int, int]]
    after: list[tuple[int, int]]

    @property
    def total(self) -> int:
        return self.counts.total()


@dataclass(order=True, frozen=True, slots=True)
class Hit:
    start: int
    end: int
    rule: str


def _candidates(value: str, key: str, enabled: frozenset[str]) -> Iterator[Hit]:
    rule = _BY_KEY.get(key)
    if rule in enabled and value:
        yield Hit(0, len(value), rule)
    if "email" in enabled:
        for match in _EMAIL.finditer(value):
            yield Hit(*match.span(), "email")
    if "ip" in enabled:
        for match in _IP.finditer(value):
            try:
                IPv4Address(match[0])
            except ValueError:
                continue
            yield Hit(*match.span(), "ip")
    if "phone" in enabled:
        for match in _PHONE.finditer(value):
            yield Hit(*match.span(), "phone")
    if enabled.intersection(_KEYS):
        for match in _ASSIGNMENT.finditer(value):
            rule = _BY_KEY.get(match["key"].lower())
            if rule in enabled:
                yield Hit(*match.span(match.lastindex), rule)


def _merge(hits: list[Hit]) -> Iterator[Hit]:
    # Overlapping masks must cover the union. A partial match must not expose the tail.
    current = None
    for hit in sorted(hits):
        if current is None or hit.start >= current.end:
            if current:
                yield current
            current = hit
        else:
            rules = {current.rule, hit.rule}
            if "custom" in rules or "private" in rules:
                rule = "custom" if "custom" in rules else "private"
            elif (current.start, current.end) == (hit.start, hit.end):
                rule = min(rules, key=("email", "ip", "phone", "user", "host").index)
            else:
                rule = hit.rule if hit.end > current.end else current.rule
            current = Hit(current.start, max(hit.end, current.end), rule)
    if current:
        yield current


class Batch:
    """Share aliases across documents until the batch is discarded."""

    def __init__(self, enabled: Iterable[str] = RULES, masks: Iterable[str] = ()):
        self.enabled = frozenset(enabled)
        self.masks = tuple(dict.fromkeys(line for line in masks if line.strip()))
        if len(self.masks) > 32 or any(len(line) > 256 for line in self.masks):
            raise InputError("Up to 32 phrases, 256 characters each")
        self._aliases: dict[str, dict[str, str]] = {rule: {} for rule in RULES}

    def _alias(self, rule: str, value: str) -> str:
        if rule in ("private", "custom"):
            return "[hidden]"
        aliases = self._aliases[rule]
        if value not in aliases:
            n = len(aliases) + 1
            aliases[value] = f"mail{n:02}@example.invalid" if rule == "email" else f"{rule}_{n:02}"
        return aliases[value]

    def _hits(self, value: str, key: str) -> Iterator[Hit]:
        hits = []
        for hit in _candidates(value, key, self.enabled):
            hits.append(hit)
            if len(hits) > MAX_MATCHES:
                raise InputError("Too many matches. Split the file into smaller parts")
        for phrase in self.masks:
            pos = value.find(phrase)
            while pos != -1:
                hits.append(Hit(pos, pos + len(phrase), "custom"))
                if len(hits) > MAX_MATCHES:
                    raise InputError("Too many matches. Use a more specific phrase")
                pos = value.find(phrase, pos + 1)
        return _merge(hits)

    def process(self, source: Document) -> Result:
        text, suffix = source.text, source.suffix
        counts = Counter()
        before, after, parts = [], [], []
        cursor = delta = 0

        def replace(start: int, end: int, new: str):
            nonlocal cursor, delta
            parts.extend((text[cursor:start], new))
            if len(before) < PREVIEW_MATCHES:
                before.append((start, end))
                after.append((start + delta, start + delta + len(new)))
            cursor = end
            delta += len(new) - (end - start)

        for field in fields(text, suffix):
            value = field.value
            escaped = value != text[field.start : field.end]
            chunks = []
            last = 0
            for hit in self._hits(value, field.key):
                counts[hit.rule] += 1
                if counts.total() > MAX_MATCHES:
                    raise InputError("Too many matches. Split the file into smaller parts")
                alias = self._alias(hit.rule, value[hit.start : hit.end])
                if escaped:
                    chunks.extend((value[last : hit.start], alias))
                    last = hit.end
                else:
                    replace(field.start + hit.start, field.start + hit.end, alias)
            # Encoded quote and Unicode escapes change offsets. Re-encode just that field.
            if chunks:
                new = "".join(chunks) + value[last:]
                new = json.dumps(new)[1:-1] if suffix in JSON_SUFFIXES else new.replace('"', '""')
                replace(field.start, field.end, new)
        parts.append(text[cursor:])
        return Result(source, "".join(parts), counts, before, after)
