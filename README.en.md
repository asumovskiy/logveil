# LogVeil

LogVeil replaces selected values in local copies of logs, JSON, JSON Lines and CSV files. If the same user appears in three files, you can still follow their activity across all three. The alias table lives in memory for one batch.

![LogVeil showing a sample gateway log before and after processing](docs/logveil.png)

```text
09:41:02  user=vera     host=office-04  src=198.51.100.24:443
09:41:02  user=user_01  host=host_01    src=ip_01:443
```

## Try the desktop app

Use Python 3.10 or newer in a virtual environment. From the repository root:

```sh
python -m pip install ".[desktop]"
python -m logveil
```

The interface is in Russian. Open `session.json` in the sample list and look for `user_01`. The same alias appears in `gateway.log` and `team.csv`. Turn off **Пользователи** to see exactly what that rule covers. Press **F3** to step through the highlighted regions.

Drop files into the window or use **Ctrl+O**. The first import replaces the samples. **Ctrl+V** adds plain text, even if the clipboard contains JSON. Use **Свои фразы** for literal, case-sensitive text such as a project name. **Экспорт** saves the current file or the whole batch in a new subfolder. The optional report contains counts and generated filenames only.

## Command line

The CLI only needs the Python standard library. Install with `python -m pip install .` and try the bundled samples:

```sh
logveil src/logveil/samples/gateway.log src/logveil/samples/session.json src/logveil/samples/team.csv -o redacted --report
```

`redacted` must not already exist. Each output gets a neutral name such as `redacted-01.log`. The order follows the command line. Processing finishes before the output directory is created.

Use `--skip host` to keep hostnames or repeat `--skip` for other categories. `--mask-file phrases.txt` reads up to 32 literal phrases, one per line, up to 256 characters each. Keep that file out of version control.

## What the rules cover

| Rule | Recognized input | Example output |
| --- | --- | --- |
| `email` | Common email address forms | `mail01@example.invalid` |
| `ip` | IPv4 dotted decimal | `ip_01` |
| `phone` | A plus sign and 10 to 15 digits, with spaces, hyphens or parentheses | `phone_01` |
| `user` | `user`, `user.name`, `username`, `login`, `account`, `actor`, `Пользователь` | `user_01` |
| `host` | `host`, `host.name`, `hostname`, `machine`, `device`, `Компьютер` | `host_01` |
| `private` | `password`, `passwd`, `token`, `api_key`, `secret`, `access_token` | `[hidden]` |

Field names are case-insensitive. In text, use `key=value` or `key: value`. Quote values containing spaces. Exact phrases and private fields take priority when matches overlap. Alias numbering depends on file order and the active rules. Addresses become labels, so tools that expect valid IPs may reject the output.

* **JSON** processing covers string values. Object keys, numeric values, ordering and whitespace are preserved. Editing an escaped string can change its escape notation. Both nested and dotted forms of `user.name` and `host.name` are recognized.
* **JSON Lines** files (`.jsonl` and `.ndjson`) must contain one JSON value per nonblank line. Blank lines and line endings are preserved. An invalid line stops the entire batch before export and reports the line number.
* **CSV:** The first nonempty row must be a header. Data rows must have the same column count. Supported separators are comma, semicolon and tab, with double-quoted fields. Headers stay unchanged. Check the delimiter before use.
* **Limits:** UTF-8 with or without BOM, 4 MiB per file, up to 50,000 matches per file. The desktop app accepts up to 24 files and 16 MiB in total. Each preview shows up to 96,000 characters and 500 highlighted regions. Copy and export use the entire result.

## Before sharing

Review the exported files. Personal names, IPv6, internal identifiers, uncommon field formats and arbitrary secrets can remain. Consistent aliases preserve relationships, and a value that already looks like an alias can be ambiguous. This tool cannot determine whether your agreement permits disclosure. All examples here are synthetic.

LogVeil does not make network requests or save a mapping file. The operating system may retain clipboard history or sync the destination folder. Use a local folder and avoid copying sensitive input to a shared clipboard.

## Development

```sh
python -m pip install -e ".[desktop,dev]"
python -m pytest -q
ruff check .
ruff format --check .
```

On Windows, `python tools/build_windows.py` builds `dist/LogVeil/LogVeil.exe`. Keep the adjacent `_internal` directory with the executable. The build is unsigned. Review the licenses of PyQt6, Qt and other bundled components before distributing a binary.
