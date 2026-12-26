"""Command-line interface with exclusive output creation and file provenance."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path

from ._core import match
from ._io import load_records
from ._version import __version__


def _source(path: Path) -> dict[str, str | int]:
    with path.open("rb") as file:
        digest = hashlib.file_digest(file, "sha256").hexdigest()
    return {"filename": path.name, "sha256": digest, "size_bytes": path.stat().st_size}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="cnpjmatch")
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)
    command = commands.add_parser("match", help="Match two establishment files")
    command.add_argument("left", type=Path)
    command.add_argument("right", type=Path)
    command.add_argument(
        "-o", "--output", type=Path, help="New JSON report path; defaults to stdout"
    )
    command.add_argument("--min-score", type=float, default=0.7)
    command.add_argument("--top-k", type=int, default=5)
    args = parser.parse_args(argv)
    try:
        sources = {"left": _source(args.left), "right": _source(args.right)}
        left, right = load_records(args.left), load_records(args.right)
        if sources != {"left": _source(args.left), "right": _source(args.right)}:
            raise ValueError("Input changed during processing")
        result = match(left, right, min_score=args.min_score, top_k=args.top_k)
        payload = json.dumps({**result, "sources": sources}, ensure_ascii=False, indent=2)
        if args.output:
            with args.output.open("x", encoding="utf-8") as file:
                file.write(payload + "\n")
        else:
            print(payload)
    except (OSError, ValueError, csv.Error) as error:
        print(f"cnpjmatch: {error}", file=sys.stderr)
        return 2
    return 0
