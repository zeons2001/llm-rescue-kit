"""Command line interface: ``llm-rescue <command>``."""

from __future__ import annotations

import argparse
import json
import sys
from typing import List, Optional

from . import __version__
from .guard import scan_prompt_injection
from .json_repair import JSONRepairError, repair_json
from .tokens import estimate_cost, estimate_tokens


def _read(path: str) -> str:
    if path == "-":
        return sys.stdin.read()
    with open(path, "r", encoding="utf-8") as fh:
        return fh.read()


def _cmd_repair(args: argparse.Namespace) -> int:
    try:
        fixed = repair_json(_read(args.file))
    except JSONRepairError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.pretty:
        fixed = json.dumps(json.loads(fixed), indent=2, ensure_ascii=False)
    print(fixed)
    return 0


def _cmd_tokens(args: argparse.Namespace) -> int:
    text = _read(args.file)
    encoding = None if args.heuristic else "cl100k_base"
    if args.input_price is None:
        print(f"~{estimate_tokens(text, encoding)} tokens")
        return 0
    est = estimate_cost(text, input_price_per_million=args.input_price,
                        output_price_per_million=args.output_price or 0.0,
                        expected_output_tokens=args.expected_output,
                        encoding=encoding)
    print(est)
    return 0


def _cmd_scan(args: argparse.Namespace) -> int:
    result = scan_prompt_injection(_read(args.file), threshold=args.threshold)
    status = "SUSPICIOUS" if result.is_suspicious else "ok"
    print(f"{status} (score={result.score:.2f})")
    for label in result.matches:
        print(f"  - {label}")
    return 2 if result.is_suspicious else 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="llm-rescue",
        description="Fix everyday problems when building with LLM APIs.")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("repair", help="repair broken JSON from an LLM reply")
    p.add_argument("file", help="file path, or - for stdin")
    p.add_argument("--pretty", action="store_true", help="indent the output")
    p.set_defaults(func=_cmd_repair)

    p = sub.add_parser("tokens", help="estimate tokens and cost of a prompt")
    p.add_argument("file", help="file path, or - for stdin")
    p.add_argument("--input-price", type=float, help="USD per 1M input tokens")
    p.add_argument("--output-price", type=float, help="USD per 1M output tokens")
    p.add_argument("--expected-output", type=int, default=0, help="expected output tokens")
    p.add_argument("--heuristic", action="store_true", help="don't use tiktoken")
    p.set_defaults(func=_cmd_tokens)

    p = sub.add_parser("scan", help="scan text for prompt-injection patterns")
    p.add_argument("file", help="file path, or - for stdin")
    p.add_argument("--threshold", type=float, default=0.5)
    p.set_defaults(func=_cmd_scan)
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
