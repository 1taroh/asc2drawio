import argparse
from pathlib import Path
import sys

from .core import convert, parse_asc, symbol_dirs


def main():
    parser = argparse.ArgumentParser(description="Convert an LTspice .asc schematic to .drawio")
    parser.add_argument("input", type=Path)
    parser.add_argument("-o", "--output", type=Path)
    parser.add_argument("--symbol-dir", type=Path, action="append", default=[], help="LTspice .asy search directory (repeatable)")
    args = parser.parse_args()
    output = args.output or args.input.with_suffix(".drawio")
    if args.input.resolve() == output.resolve():
        parser.error("Output must differ from input")
    try:
        circuit = parse_asc(args.input)
        result = convert(circuit, symbol_dirs(args.symbol_dir))
        output.write_text(result, encoding="utf-8")
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Error: {exc}\n")
    for warning in dict.fromkeys(circuit.warnings):
        print(f"Warning: {warning}", file=sys.stderr)
    print(output)


if __name__ == "__main__":
    main()
