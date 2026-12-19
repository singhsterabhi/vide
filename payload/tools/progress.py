"""What a vide run has produced so far, for the live run page (tools.companion).

    snapshot(run_dir) -> dict   everything the page shows, read fresh from the run folder
    media_roots(run_dir)        the folders the page may serve files from

The stage comes from tools.run_state, so the page is right after a resume and nothing has to be
pushed to it: each stage only writes its files as usual.
"""

from __future__ import annotations

import json
from pathlib import Path

from tools.run_state import latest_version, next_stage

STEPS = [
    ("brief", "Brief", ["intake"]),
    ("footage", "Footage", ["analyze"]),
    ("questions", "Questions", ["questions"]),
    ("shortlist", "Hook and song", ["shortlist", "pick"]),
    ("plan", "Plan", ["plan", "review"]),
    ("build", "Build", ["build"]),
    ("checks", "Checks", ["verify"]),
    ("done", "Done", ["done"]),
]
VIDEO = {".mp4", ".mov", ".m4v"}
PHOTO = {".jpg", ".jpeg", ".png", ".heic", ".webp"}


def _json(path: Path):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return None  # missing, or caught half-written: the next poll picks it up


def _text(path: Path) -> str | None:
    try:
        return path.read_text()
    except OSError:
        return None


def steps(stage: str) -> list[dict]:
    current = next(i for i, (_, _, stages) in enumerate(STEPS) if stage in stages)
    result = []
    for i, (key, label, _) in enumerate(STEPS):
        status = "done" if i < current or stage == "done" else "current" if i == current else "todo"
        result.append({"key": key, "label": label, "status": status})
    return result


def assets(run_dir: Path, brief: dict | None) -> list[dict]:
    """Every photo and clip in the footage folder, with its analysis once one is written."""
    if not brief:
        return []
    folder = Path(brief["footageDir"])
    known: dict[str, dict] = {}
    for name in ("footage.new.json", "footage.json"):  # the catalogue wins over the new-files analysis
        for item in (_json(run_dir / name) or {}).get("items", []):
            known[item["file"]] = item
    files = sorted(p for p in folder.iterdir() if p.is_file() and not p.name.startswith(".")
                   and p.suffix.lower() in VIDEO | PHOTO) if folder.is_dir() else []
    names = [p.name for p in files] + sorted(set(known) - {p.name for p in files})
    result = []
    for name in names:
        item = known.get(name, {})
        sheet = run_dir / "footage-sheets" / f"{Path(name).stem}.jpg"
        result.append({
            "file": name, "path": str(folder / name),
            "kind": item.get("kind") or ("video" if Path(name).suffix.lower() in VIDEO else "photo"),
            "durationSeconds": item.get("durationSeconds"),
            "segments": item.get("segments", []),
            "sheet": str(sheet) if sheet.is_file() else None,
        })
    return result


def _build(plan: dict | None, log: dict | None) -> dict | None:
    if log is None:
        return None
    plan = plan or {}
    return {
        "shots": {"placed": len(log.get("shots", [])), "planned": len(plan.get("shots", []))},
        "graphics": {"placed": len(log.get("graphics", [])), "planned": len(plan.get("graphics", []))},
        "transitions": len(log.get("transitions", [])),
        "music": bool(log.get("music")),
        "complete": log.get("complete") is True,
        "deviations": log.get("deviations", []),
        "projectName": log.get("projectName"),
    }


def snapshot(run_dir: Path) -> dict:
    run_dir = Path(run_dir)
    state = next_stage(run_dir)
    stage, version = state["stage"], state["version"]
    brief = _json(run_dir / "brief.json") if stage != "intake" else None
    vdir = run_dir / f"v{version}"
    plan = _json(vdir / "reel-plan.json")
    verify = _json(vdir / "verify.json")
    return {
        "runName": run_dir.name,
        "stage": stage,
        "version": version,
        "reason": state["reason"],
        "steps": steps(stage),
        "brief": brief and {k: brief.get(k) for k in ("title", "styleDescription", "targetSeconds", "footageDir", "references", "referenceMode", "avoid")},
        "assets": assets(run_dir, brief),
        "style": _text(run_dir / "style.md"),
        "shortlist": _text(run_dir / "shortlist.md"),
        "picks": _json(run_dir / "picks.json"),
        "plan": plan and {"version": plan.get("version", version), "approved": plan.get("approved") is True,
                          "concept": plan.get("concept"), "markdown": _text(vdir / "reel-plan.md"), "shots": plan.get("shots", [])},
        "build": _build(plan, _json(vdir / "build-log.json")),
        "checks": verify if isinstance(verify, dict) else None,
        "export": verify.get("exportPath") if stage == "done" and isinstance(verify, dict) else None,
    }


def media_roots(run_dir: Path) -> list[Path]:
    """Folders the page may serve from: the run, its footage and references, and where it exports."""
    run_dir = Path(run_dir)
    roots = [run_dir.resolve()]
    brief = _json(run_dir / "brief.json") or {}
    if brief.get("footageDir"):
        roots.append(Path(brief["footageDir"]).resolve())
    for ref in brief.get("references", []):
        roots.append(Path(ref["path"]).resolve().parent)
    for v in range(1, latest_version(run_dir) + 1):
        for name in ("build-log.json", "verify.json"):
            path = (_json(run_dir / f"v{v}" / name) or {}).get("exportPath")
            if isinstance(path, str):
                roots.append(Path(path).resolve().parent)
    return list(dict.fromkeys(roots))


def allowed(path: Path, roots: list[Path]) -> bool:
    target = Path(path).resolve()
    return any(target.is_relative_to(root) for root in roots)
