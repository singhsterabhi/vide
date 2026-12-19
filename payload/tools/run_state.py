"""Report the next vide stage for a run folder.

    uv run python -m tools.run_state <run_dir>

Stages, in order: intake, analyze, questions, shortlist, pick, plan, review, build, verify, done.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from tools.validate import validate

STAGES = ["intake", "analyze", "questions", "shortlist", "pick", "plan", "review", "build", "verify", "done"]


def _problem(schema: str, path: Path) -> str | None:
    """None when the file exists and is valid, else a one-line reason."""
    if not path.exists():
        return f"{path.name} is missing"
    errors = validate(schema, path)
    return f"{path.name} is invalid: {errors[0]}" if errors else None


def latest_version(run_dir: Path) -> int:
    versions = [int(m.group(1)) for p in run_dir.glob("v*") if p.is_dir() and (m := re.fullmatch(r"v(\d+)", p.name))]
    return max(versions, default=1)


def next_stage(run_dir: Path) -> dict:
    run_dir = Path(run_dir)
    version = latest_version(run_dir) if run_dir.is_dir() else 1

    def result(stage: str, reason: str) -> dict:
        return {"stage": stage, "version": version, "reason": reason}

    if reason := _problem("brief", run_dir / "brief.json"):
        return result("intake", reason)

    brief = json.loads((run_dir / "brief.json").read_text())
    for ref in brief["references"]:
        if reason := _problem("reference-analysis", run_dir / "references" / f"{ref['slug']}.analysis.json"):
            return result("analyze", f"references/{reason}")
    if reason := _problem("footage", run_dir / "footage.json"):
        return result("analyze", reason)
    if not (run_dir / "style.md").exists():
        return result("analyze", "style.md is missing")

    # Runs made before the questions stage have no referenceMode in the brief; they skip it.
    if "referenceMode" in brief:
        if reason := _problem("decisions", run_dir / "decisions.json"):
            return result("questions", reason)
        decisions = json.loads((run_dir / "decisions.json").read_text())
        open_ids = [q["id"] for q in decisions["questions"] if q["answer"] is None]
        if open_ids:
            return result("questions", f"decisions.json has unanswered questions: {', '.join(open_ids)}")
        if decisions["complete"] is not True:
            return result("questions", "decisions.json is not marked complete")
        if brief["targetSeconds"] is None:
            return result("questions", "brief.json has no targetSeconds; the questions stage sets it")

    if not (run_dir / "shortlist.md").exists():
        return result("shortlist", "shortlist.md is missing")
    if reason := _problem("picks", run_dir / "picks.json"):
        return result("pick", reason)

    vdir = run_dir / f"v{version}"
    if reason := _problem("reel-plan", vdir / "reel-plan.json"):
        return result("plan", f"v{version}/{reason}")
    plan = json.loads((vdir / "reel-plan.json").read_text())
    if plan.get("approved") is not True:
        return result("review", f"v{version}/reel-plan.json is not approved")

    if reason := _problem("build-log", vdir / "build-log.json"):
        return result("build", f"v{version}/{reason}")
    if json.loads((vdir / "build-log.json").read_text()).get("complete") is not True:
        return result("build", f"v{version}/build-log.json is not complete")

    verify = vdir / "verify.json"
    if not verify.exists():
        return result("verify", f"v{version}/verify.json is missing")
    try:
        if not isinstance(json.loads(verify.read_text()).get("exportPath"), str):
            return result("verify", f"v{version}/verify.json has no exportPath")
    except (json.JSONDecodeError, AttributeError, UnicodeDecodeError) as exc:
        return result("verify", f"v{version}/verify.json is invalid JSON: {exc}")
    return result("done", f"v{version} is built and verified")


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print("usage: python -m tools.run_state <run_dir>", file=sys.stderr)
        return 2
    print(json.dumps(next_stage(Path(argv[0])), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
