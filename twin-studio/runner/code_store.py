"""Read-only export of a twin version from git into twin-studio/.cache/code/<commit>/."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
from pathlib import Path

STUDIO = Path(__file__).resolve().parents[1]
CACHE = STUDIO / ".cache" / "code"
SCRIPTS = "ros2_yolo_ws/scripts"
FILES = [
    "sim/__init__.py", "sim/twin/__init__.py", "sim/twin/scenarios.py", "sim/twin/score.py",
    "sim/twin/world.py", "sim/twin/world_node.py",
    f"{SCRIPTS}/Lidar/lidar_sectorizer_node.py", f"{SCRIPTS}/Image/sync_fusion_node.py",
    f"{SCRIPTS}/Image/fusion_prob_node.py", f"{SCRIPTS}/MAIN/Control/follow_stop_node.py",
]


def versions() -> dict:
    out = json.loads((STUDIO / "code_versions.json").read_text(encoding="utf-8"))
    local = STUDIO / "code_versions.local.json"  # versions only this PC has; not in git
    if local.exists():
        out["versions"] += json.loads(local.read_text(encoding="utf-8"))["versions"]
    return out


def find(version_id: str) -> dict:
    for v in versions()["versions"]:
        if v["id"] == version_id:
            return v
    raise SystemExit(f"unknown code version {version_id!r}")


def _git(repo: Path, *args: str) -> bytes:
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True)
    if done.returncode:
        raise RuntimeError(done.stderr.decode("utf-8", "replace").strip())
    return done.stdout


def export(version_id: str) -> tuple[Path, dict]:
    """The folder holding the version's files, and what they are: {id, label, commit, files: {path: md5}}.

    "dir:<folder>" is a working copy being edited (runner/tune.py only; the app accepts listed versions only).
    """
    if version_id.startswith("dir:"):
        folder = Path(version_id[4:]).resolve()
        md5 = {name: hashlib.md5((folder / name).read_bytes()).hexdigest() for name in FILES}
        return folder, {"id": version_id, "label": "working copy", "commit": None, "files": md5}
    v = find(version_id)
    known = sorted(p for p in CACHE.glob(f"{v['commit']}*") if (p / "CODE.json").exists())
    if known:
        return known[0], json.loads((known[0] / "CODE.json").read_text(encoding="utf-8"))
    repo = (STUDIO / v["repo"]).resolve()
    commit = _git(repo, "rev-parse", "--verify", f"{v['commit']}^{{commit}}").decode().strip()
    final = CACHE / commit
    part = CACHE / f".{commit}.{os.getpid()}"
    md5 = {}
    for name in FILES:
        blob = _git(repo, "cat-file", "blob", f"{commit}:{name}")  # exact bytes, no line-ending conversion
        (part / name).parent.mkdir(parents=True, exist_ok=True)
        (part / name).write_bytes(blob)
        md5[name] = hashlib.md5(blob).hexdigest()
    info = {"id": v["id"], "label": v["label"], "commit": commit, "files": md5}
    (part / "CODE.json").write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")
    try:
        part.rename(final)
    except OSError:  # another run exported the same commit first
        if not (final / "CODE.json").exists():
            raise
    return final, info
