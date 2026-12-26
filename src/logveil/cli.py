import argparse
import sys
from pathlib import Path

from .core import RULES, Batch, InputError
from .files import export, read_document


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="logveil", description="Pseudonymize local UTF-8 files.")
    parser.add_argument("files", type=Path, nargs="+")
    parser.add_argument("-o", "--output", type=Path, required=True, help="new output directory")
    parser.add_argument("--skip", action="append", default=[], choices=sorted(RULES))
    parser.add_argument(
        "--mask-file", type=Path, help="UTF-8 file with one literal phrase per line"
    )
    parser.add_argument(
        "--report", action="store_true", help="include per-file counts in report.json"
    )
    args = parser.parse_args(argv)
    try:
        masks = (
            args.mask_file.read_text(encoding="utf-8-sig").splitlines() if args.mask_file else ()
        )
        batch = Batch(RULES.difference(args.skip), masks)
        results = [batch.process(read_document(path)) for path in args.files]
        export(results, args.output, args.report)
    except (OSError, InputError, UnicodeError) as exc:
        print(f"logveil: {exc}", file=sys.stderr)
        return 1
    print(f"{len(results)} file(s), {sum(result.total for result in results)} replacement(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
