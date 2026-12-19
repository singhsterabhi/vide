"""Validate a JSON file against one of the vide schemas.

    uv run python -m tools.validate <schema_name> <file>
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from jsonschema import Draft202012Validator

SCHEMA_DIR = Path(__file__).resolve().parent.parent / "schemas"


def load_schema(schema_name: str) -> dict:
    return json.loads((SCHEMA_DIR / f"{schema_name}.schema.json").read_text())


def validate_data(schema_name: str, data) -> list[str]:
    validator = Draft202012Validator(load_schema(schema_name))
    errors = sorted(validator.iter_errors(data), key=lambda e: [str(p) for p in e.absolute_path])
    out = []
    for e in errors:
        pointer = "/" + "/".join(str(p) for p in e.absolute_path) if e.absolute_path else "<root>"
        out.append(f"{pointer}: {e.message}")
    return out


def validate(schema_name: str, path: Path) -> list[str]:
    try:
        data = json.loads(Path(path).read_text())
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        return [f"<root>: invalid JSON: {exc}"]
    except OSError as exc:
        return [f"<root>: cannot read file: {exc}"]
    return validate_data(schema_name, data)


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 2:
        print("usage: python -m tools.validate <schema_name> <file>", file=sys.stderr)
        return 2
    if not (SCHEMA_DIR / f"{argv[0]}.schema.json").exists():
        names = sorted(p.name.removesuffix(".schema.json") for p in SCHEMA_DIR.glob("*.schema.json"))
        print(f"unknown schema '{argv[0]}'. Known: {', '.join(names)}", file=sys.stderr)
        return 2
    errors = validate(argv[0], Path(argv[1]))
    if errors:
        print("\n".join(errors))
        return 1
    print("OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
