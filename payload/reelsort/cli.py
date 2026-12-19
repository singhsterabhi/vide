"""reelsort: turn a folder of travel clips into shortlisted shots.

Typical run:
    reelsort scenes  ~/Movies/trip
    reelsort quality ~/Movies/trip
    reelsort index   ~/Movies/trip
    reelsort search  ~/Movies/trip "person walking toward ocean"
    reelsort hooks   ~/Movies/trip --vision
    reelsort beats   song.mp3

Results live in <folder>/.reelsort/ (manifest.json, embeddings.npz).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .video import load_manifest, save_manifest


def _out(folder: Path) -> Path:
    return folder / ".reelsort"


def _name(shot: dict) -> str:
    return f"{shot['id']:<34} {shot['start']:>7.2f}-{shot['end']:<7.2f}"


def cmd_scenes(args) -> None:
    from .scenes import detect_shots

    manifest = detect_shots(args.folder, args.min_shot)
    save_manifest(_out(args.folder), manifest)
    for shot in manifest["shots"]:
        print(_name(shot))
    print(f"\n{len(manifest['shots'])} shots written to {_out(args.folder) / 'manifest.json'}")


def cmd_quality(args) -> None:
    from . import quality

    manifest = load_manifest(_out(args.folder))
    quality.run(manifest, args.min_sharpness, args.max_dark, args.max_bright)
    save_manifest(_out(args.folder), manifest)
    for shot in manifest["shots"]:
        q = shot["quality"] or {}
        verdict = "DROP " + ",".join(shot["drop"]) if shot["drop"] else "keep"
        print(
            f"{_name(shot)} sharp={q.get('sharpness', '-'):<7} dark={q.get('dark_fraction', '-'):<6}"
            f" bright={q.get('bright_fraction', '-'):<6} {verdict}"
        )
    kept = sum(not s["drop"] for s in manifest["shots"])
    print(f"\nkept {kept} of {len(manifest['shots'])} shots")


def cmd_index(args) -> None:
    from .embed import build_index

    out = _out(args.folder)
    print(f"indexed {build_index(load_manifest(out), out)} shots")


def cmd_search(args) -> None:
    from .embed import search

    out = _out(args.folder)
    shots = {s["id"]: s for s in load_manifest(out)["shots"]}
    for shot_id, score in search(out, args.query, args.top):
        print(f"{score:6.3f}  {_name(shots[shot_id])}")


def cmd_hooks(args) -> None:
    from . import hooks

    manifest = load_manifest(_out(args.folder))
    hooks.run(manifest, args.vision)
    save_manifest(_out(args.folder), manifest)
    for shot in hooks.ranked(manifest)[: args.top]:
        h = shot["hook"]
        line = f"{_name(shot)} motion={h['motion']:<5}"
        if "vision" in h:
            line += f" total={h['total']:<3} criteria_met={h['criteria_met']}  {h['vision']['reason']}"
        print(line)


def cmd_beats(args) -> None:
    from .beats import detect_beats

    result = detect_beats(args.audio)
    target = args.audio.with_suffix(".beats.json")
    target.write_text(json.dumps(result, indent=2))
    print(f"{result['tempo_bpm']} bpm, {len(result['beats'])} beats, written to {target}")


def main() -> None:
    parser = argparse.ArgumentParser(prog="reelsort", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(required=True)

    p = sub.add_parser("scenes", help="split clips into shots")
    p.add_argument("folder", type=Path)
    p.add_argument("--min-shot", type=float, default=1.0, help="ignore shots shorter than this many seconds")
    p.set_defaults(func=cmd_scenes)

    p = sub.add_parser("quality", help="flag blurry or badly exposed shots")
    p.add_argument("folder", type=Path)
    p.add_argument("--min-sharpness", type=float, default=30.0, help="Laplacian variance below this is blurry")
    p.add_argument("--max-dark", type=float, default=0.9, help="fraction of near-black pixels allowed")
    p.add_argument("--max-bright", type=float, default=0.5, help="fraction of blown-out pixels allowed")
    p.set_defaults(func=cmd_quality)

    p = sub.add_parser("index", help="embed kept shots for text search")
    p.add_argument("folder", type=Path)
    p.set_defaults(func=cmd_index)

    p = sub.add_parser("search", help="find shots by description")
    p.add_argument("folder", type=Path)
    p.add_argument("query")
    p.add_argument("--top", type=int, default=10)
    p.set_defaults(func=cmd_search)

    p = sub.add_parser("hooks", help="rank shots as hook candidates")
    p.add_argument("folder", type=Path)
    p.add_argument("--vision", action="store_true", help="also score with Claude (needs ANTHROPIC_API_KEY)")
    p.add_argument("--top", type=int, default=10)
    p.set_defaults(func=cmd_hooks)

    p = sub.add_parser("beats", help="beat timestamps for an audio file")
    p.add_argument("audio", type=Path)
    p.set_defaults(func=cmd_beats)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
