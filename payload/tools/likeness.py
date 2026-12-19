"""Compare a planned reel with its reference reels, on numbers both sides have.

    uv run python -m tools.likeness <run_dir> [--version N] [--write]

Reads brief.json (reference mode and what each reference is for), the reference analyses
and vN/reel-plan.json. Prints a table as JSON; --write also saves vN/likeness.json.

How the result is judged depends on brief.referenceMode:
  close  a metric within 25% of the reference is "match", otherwise "differs"
  loose  within 60% is "near", otherwise "differs"; nothing here is a failure
  none   no reference: the reel's own numbers are listed and nothing is compared

Runs made before referenceMode existed count as close. This compares structure only
(pace, text, transitions). It cannot say whether the reel feels like the reference.
"""

from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path

from tools.run_state import latest_version

# metric -> the aspect of a reference it belongs to (see `use` in the brief schema)
ASPECT = {
    "medianShotSeconds": "pacing",
    "cutsPerSecond": "pacing",
    "shortShotShare": "pacing",
    "endingHoldRatio": "pacing",
    "textCoverage": "text",
    "transitionsPer10s": "transitions",
}
LABEL = {
    "medianShotSeconds": "median shot length (s)",
    "cutsPerSecond": "cuts per second",
    "shortShotShare": "share of shots two beats or shorter",
    "endingHoldRatio": "last shot length / median shot length",
    "textCoverage": "share of the reel with text or graphics on screen",
    "transitionsPer10s": "transitions per 10 s",
}
TOLERANCE = {"close": 0.25, "loose": 0.60}


def covered(intervals: list[tuple[float, float]], duration: float) -> float:
    total, end = 0.0, 0.0
    for a, b in sorted(intervals):
        a, b = max(a, end), min(b, duration)
        if b > a:
            total += b - a
            end = b
    return total / duration if duration else 0.0


def _metrics(durations: list[float], beats: list[float | None], text: list[tuple[float, float]],
             transitions: int, duration: float) -> dict:
    median = statistics.median(durations)
    known = [b for b in beats if b is not None]
    return {
        "medianShotSeconds": round(median, 3),
        "cutsPerSecond": round((len(durations) - 1) / duration, 3) if duration else None,
        "shortShotShare": round(sum(b <= 2.25 for b in known) / len(known), 3) if known else None,
        "endingHoldRatio": round(durations[-1] / median, 2) if median else None,
        "textCoverage": round(covered(text, duration), 3),
        "transitionsPer10s": round(transitions / duration * 10, 2) if duration else None,
    }


def reference_metrics(analysis: dict) -> dict:
    shots = analysis["shots"]
    return _metrics(
        [s["duration"] for s in shots],
        [s.get("beats") for s in shots],
        [(t["start"], t["end"]) for t in analysis["text"]],
        len(analysis["transitions"]),
        analysis["source"]["durationSeconds"],
    )


def plan_metrics(plan: dict) -> dict:
    shots = plan["shots"]
    # Full-frame wipes are transitions, not text on screen.
    text = [(g["start"], g["end"]) for g in plan["graphics"] if g.get("component") != "PaperWipe"]
    return _metrics(
        [s["end"] - s["start"] for s in shots],
        [s.get("beats") for s in shots],
        text,
        sum(1 for s in shots[1:] if s.get("transitionIn")),
        plan["reelDuration"],
    )


def verdict(reel: float | None, ref: float | None, mode: str) -> str:
    if reel is None or ref is None:
        return "not measured"
    tol = TOLERANCE[mode]
    # Shares near zero make a relative test meaningless, so allow an absolute 0.1 as well.
    close_enough = abs(reel - ref) <= max(tol * abs(ref), 0.1 if max(abs(reel), abs(ref)) <= 1 else 0)
    return ("match" if mode == "close" else "near") if close_enough else "differs"


def compare(run_dir: Path, version: int | None = None) -> dict:
    run_dir = Path(run_dir)
    version = version or latest_version(run_dir)
    brief = json.loads((run_dir / "brief.json").read_text())
    plan = json.loads((run_dir / f"v{version}" / "reel-plan.json").read_text())
    refs = brief["references"]
    mode = brief.get("referenceMode") or ("close" if refs else "none")
    if not refs:
        mode = "none"
    reel = plan_metrics(plan)

    per_ref = {}
    for ref in refs:
        analysis = json.loads((run_dir / "references" / f"{ref['slug']}.analysis.json").read_text())
        per_ref[ref["slug"]] = {"use": ref.get("use") or [], "metrics": reference_metrics(analysis)}

    rows = []
    for key, aspect in ASPECT.items():
        row = {"metric": key, "label": LABEL[key], "aspect": aspect, "reel": reel[key]}
        if mode != "none":
            # Use the references named for this aspect; if none is, use all of them.
            named = [s for s, r in per_ref.items() if aspect in r["use"]]
            slugs = named or list(per_ref)
            values = [per_ref[s]["metrics"][key] for s in slugs if per_ref[s]["metrics"][key] is not None]
            ref_value = round(statistics.mean(values), 3) if values else None
            row.update({"reference": ref_value, "from": slugs, "result": verdict(reel[key], ref_value, mode)})
        rows.append(row)

    return {
        "version": version,
        "mode": mode,
        "rows": rows,
        "references": per_ref,
        "note": "Structure only: pace, text coverage and transition count. Not a judgement of look or feel.",
    }


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    write = "--write" in argv
    argv = [a for a in argv if a != "--write"]
    version = None
    if "--version" in argv:
        i = argv.index("--version")
        try:
            version = int(argv[i + 1])
        except (IndexError, ValueError):
            print("likeness: --version needs a number", file=sys.stderr)
            return 2
        del argv[i:i + 2]
    if len(argv) != 1:
        print("usage: python -m tools.likeness <run_dir> [--version N] [--write]", file=sys.stderr)
        return 2
    try:
        result = compare(Path(argv[0]), version)
    except FileNotFoundError as exc:
        print(f"likeness: missing file: {exc.filename}", file=sys.stderr)
        return 1
    text = json.dumps(result, indent=2)
    if write:
        (Path(argv[0]) / f"v{result['version']}" / "likeness.json").write_text(text + "\n")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
