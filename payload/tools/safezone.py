"""Check transparent 1080x1920 stills for anything drawn in the reel safe zones.

    uv run python -m tools.safezone <png> [<png> ...]

Nothing opaque may sit in the bottom fifth (y >= 1536) or the right 10% (x >= 972).
"""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image

WIDTH, HEIGHT = 1080, 1920
RIGHT, BOTTOM = 972, 1536
ALPHA_MIN = 16


def check(png: Path, allow_empty: bool = False) -> list[str]:
    img = Image.open(png).convert("RGBA")
    if img.size != (WIDTH, HEIGHT):
        return [f"{Path(png).name}: size is {img.size[0]}x{img.size[1]}, expected 1080x1920"]
    alpha = img.getchannel("A").point(lambda a: 255 if a > ALPHA_MIN else 0)
    if alpha.getbbox() is None:
        return [] if allow_empty else [f"{Path(png).name}: still is empty (nothing drawn at this frame; set stillAt to a moment when the graphic is visible)"]
    errors = []
    right = alpha.crop((RIGHT, 0, WIDTH, BOTTOM)).getbbox()
    if right:
        errors.append(f"{Path(png).name}: content in the right 10% (x up to {RIGHT + right[2]}, limit {RIGHT})")
    bottom = alpha.crop((0, BOTTOM, WIDTH, HEIGHT)).getbbox()
    if bottom:
        errors.append(f"{Path(png).name}: content in the bottom fifth (y up to {BOTTOM + bottom[3]}, limit {BOTTOM})")
    return errors


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if not argv:
        print("usage: python -m tools.safezone <png> [<png> ...]", file=sys.stderr)
        return 2
    errors = [e for p in argv for e in check(Path(p))]
    print("\n".join(errors) if errors else "OK")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
