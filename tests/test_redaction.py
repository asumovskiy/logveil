import csv
import io
import json
import random

import pytest

from logveil.core import RULES, Batch, Document, InputError


def process(text, name="test.log", **options):
    return Batch(**options).process(Document(name, text))


def test_same_person_across_three_formats():
    batch = Batch()
    log = batch.process(Document("a.log", "user=lea email=lea@demo.test host=dev-04"))
    data = batch.process(Document("b.json", '{"actor":{"user":"lea","mail":"lea@demo.test"}}'))
    sheet = batch.process(Document("c.csv", "host;login;comment\r\ndev-04;lea;lea@demo.test\r\n"))
    assert log.text == "user=user_01 email=mail01@example.invalid host=host_01"
    assert json.loads(data.text)["actor"] == {"user": "user_01", "mail": "mail01@example.invalid"}
    assert sheet.text == "host;login;comment\r\nhost_01;user_01;mail01@example.invalid\r\n"


def test_aliases_are_local_to_one_batch():
    result = process("10.1.0.4 10.1.0.7 10.1.0.4")
    assert result.text == "ip_01 ip_02 ip_01"
    assert result.counts == {"ip": 3}
    assert process("10.1.0.7").text == "ip_01"


def test_ignore_invalid_addresses_and_versions():
    text = "999.1.1.1 10.20.30.40.50 2026-01-02 10:20:46 doc_v2.3.4.5"
    assert process(text).text == text
    assert process("src=10.0.0.1:443").text == "src=ip_01:443"


def test_free_text_quotes_and_overlap():
    text = 'login="a@demo.test" HOST=10.0.0.1 phone=+7 (900) 123-45-67 api_key="a b"'
    result = process(text)
    assert (
        result.text == 'login="mail01@example.invalid" HOST=ip_01 phone=phone_01 api_key="[hidden]"'
    )
    assert result.total == 4


def test_literal_is_exact_not_regex_and_wins_over_automatic_rule():
    result = process("[R.3] R13 a@demo.test", masks=("[R.3]", "a@demo.test"))
    assert result.text == "[hidden] R13 [hidden]"
    assert result.counts == {"custom": 2}


def test_overlapping_masks_do_not_leave_a_partial_value():
    assert process("abcd123", masks=("abcd", "cd123")).text == "[hidden]"


def test_selected_rules():
    text = "login=lea host=srv email=a@b.test"
    assert process(text, enabled=set()).text == text
    assert process(text, enabled=RULES - {"user", "host"}).text.endswith("mail01@example.invalid")
    assert process(text, enabled={"host"}).text == "login=lea host=host_01 email=a@b.test"


def test_json_preserves_whitespace_escaped_content_and_large_numbers():
    text = r'{ "a": ["\u0434\nlea\u0040demo.test", {"user":"lea"}], "n": 1.0e+80 }'
    result = process(text, "file.json")
    assert json.loads(result.text)["a"] == ["д\nmail01@example.invalid", {"user": "user_01"}]
    assert result.text.endswith(', "n": 1.0e+80 }')
    assert process(text, "file.json", enabled=set()).text == text


def test_csv_quotes_newlines_and_unmodified_delimiters():
    text = 'user,notes,token\r\n"a,b","first\r\n""lea@demo.test""",secret1\r\n'
    result = process(text, "file.csv")
    rows = list(csv.reader(io.StringIO(result.text, newline="")))
    assert rows[1] == ["user_01", 'first\r\n"mail01@example.invalid"', "[hidden]"]
    assert process(text, "file.csv", enabled=set()).text == text


@pytest.mark.parametrize(
    ("name", "text"),
    [
        ("a.json", '{"test":"unterminated'),
        ("a.json", "[NaN]"),
        ("b.csv", 'name,email\n"broken,ok'),
        ("b.csv", "one,two\nthree"),
    ],
)
def test_invalid_input_never_falls_back_to_raw_text(name, text):
    with pytest.raises(InputError):
        process(text, name)


def test_offsets_refer_to_actual_text_even_after_substitutions():
    source = "🗃 src=10.1.2.3, host=dc5\r\nuser=olga"
    result = process(source)
    assert [source[a:b] for a, b in result.before] == ["10.1.2.3", "dc5", "olga"]
    assert [result.text[a:b] for a, b in result.after] == ["ip_01", "host_01", "user_01"]


def test_escaped_quotes_in_a_log_field():
    assert process(r'token="sample\" tail" status=ok').text == 'token="[hidden]" status=ok'


def test_non_ascii_near_field_name():
    assert process("logİn=test").text == "logİn=test"


def test_structured_values_inside_array():
    text = '{"host":["desk-5","desk-7"],"user":{"name":"kay"},"next":"unrelated"}'
    data = json.loads(process(text, "test.json").text)
    assert data["host"] == ["host_01", "host_02"]
    assert data["user"] == {"name": "user_01"}
    assert data["next"] == "unrelated"


def test_one_alias_for_mail_and_endpoint_events():
    batch = Batch()
    mail = Document("mail.csv", "Пользователь;Компьютер\r\nalisa;MX-02\r\n")
    assert batch.process(mail).text == "Пользователь;Компьютер\r\nuser_01;host_01\r\n"
    records = (
        '{"User":{"Name":"alisa"},"host":{"name":"WS-014"},"file":{"name":"invoice"}}\r\n'
        '  \r\n{"actor":"alisa","host.name":"MX-02","code":1117}'
    )
    result = batch.process(Document("events.JSONL", records))
    assert result.text == (
        '{"User":{"Name":"user_01"},"host":{"name":"host_02"},"file":{"name":"invoice"}}\r\n'
        '  \r\n{"actor":"user_01","host.name":"host_01","code":1117}'
    )
    assert result.counts == {"user": 2, "host": 2}
    assert [records[a:b] for a, b in result.before] == ["alisa", "WS-014", "alisa", "MX-02"]
    assert [result.text[a:b] for a, b in result.after] == [
        "user_01",
        "host_02",
        "user_01",
        "host_01",
    ]


def test_json_name_is_scoped_to_its_immediate_parent():
    text = (
        '{"user":[{"name":"kay","file":{"name":"log"},"id":9}, {"name":"lev"}],'
        '"host":{"name":["pc1","pc2"]},"name":"keep","user.name":"kay"}'
    )
    data = json.loads(process(text, "file.json").text)
    assert data == {
        "user": [{"name": "user_01", "file": {"name": "log"}, "id": 9}, {"name": "user_02"}],
        "host": {"name": ["host_01", "host_02"]},
        "name": "keep",
        "user.name": "user_01",
    }
    assert process(text, "file.json", enabled=set()).text == text
    assert process("userXname=keep host.name=pc").text == "userXname=keep host.name=host_01"


@pytest.mark.parametrize("ext", [".ndjson", ".jsonl"])
def test_escaped_values_and_unicode_line_separator(ext):
    first = '{"name":"A\u2028B","user":"k\\u0061y"}\n'
    last = r'{"message":"say \"hello\"\nuser=kay","value":1e+19}'
    result = process(first + last, "events" + ext)
    before, after = result.text.split("\n")
    assert json.loads(before) == {"name": "A\u2028B", "user": "user_01"}
    assert json.loads(after)["message"] == 'say "hello"\nuser=user_01'
    assert after.endswith('"value":1e+19}')
    assert process(first + last, "events" + ext, enabled=set()).text == first + last


@pytest.mark.parametrize("delimiter", [",", ";", "\t"])
def test_csv_edits_preserve_unrelated_cells(delimiter):
    rng = random.Random(7)
    samples = ['test"1', '"', "День", "test\n123", "a,b", "🍀", "line\r\ntwo", "x\t23", "x;y", ""]
    rows = [[rng.choice(samples), "10.1.2.3", rng.choice(samples)] for _ in range(200)]
    buf = io.StringIO(newline="")
    writer = csv.writer(buf, delimiter=delimiter)
    writer.writerow(["name", "src", "notes"])
    writer.writerows(rows)
    result = process(buf.getvalue(), "test.csv")
    output = list(csv.reader(io.StringIO(result.text, newline=""), delimiter=delimiter))
    assert output[1:] == [[left, "ip_01", right] for left, _, right in rows]
