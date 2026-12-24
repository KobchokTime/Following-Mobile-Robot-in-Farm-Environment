"""Restore selected FollowerSim evidence from GitHub Releases. Python 3.10+."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parent


def verify(path, size, digest):
    if not path.is_file() or path.stat().st_size != size:
        raise ValueError(f"Missing file or size mismatch: {path}")
    h = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1 << 20), b""):
            h.update(chunk)
    if h.hexdigest() != digest:
        raise ValueError(f"SHA-256 mismatch: {path}")


def restore_r4(check_only):
    """Recover the exact pinned source without bundling a machine-specific default."""
    relative = "ros2_yolo_ws/scripts/ros2_yolo_live.py"
    root = ROOT / "FollowerSim_R4"
    target_path = root / relative
    if target_path.resolve() != target_path:
        raise ValueError(f"Refusing redirected path: {target_path}")
    digest = next(line.split()[0] for line in
                  (root / "provenance.txt").read_text().splitlines()
                  if line.endswith(" " + relative))
    if not check_only and not target_path.exists():
        source = (ROOT.parent / relative).read_bytes().splitlines()
        key = b"self.declare_parameter('model_path',"
        defaults = [line for line in source if key in line]
        if len(defaults) != 1:
            raise ValueError("Use the full repository at the FollowerSim release tag")
        template = target_path.with_suffix(".py.in").read_bytes().splitlines(keepends=True)
        data = b"".join(defaults[0] + b"\r\n" if key in line else line for line in template)
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError("R4 source mismatch. Use the full repository at the release tag")
        with target_path.open("xb") as out:
            out.write(data)
    for line in (root / "provenance.txt").read_text().splitlines()[1:]:
        expected, path = line.split()
        local = root / path
        verify(local, local.stat().st_size, expected)
    print("Verified R4 provenance.")


def target(name, run):
    parts = name.split("/")
    if (parts[:2] != ["FollowerSim_R5", run] or len(parts) < 3
            or any(p in {"", ".", ".."} or "\\" in p or ":" in p for p in parts)
            or not name.endswith((".gz", "/review.html"))):
        raise ValueError(f"Invalid member: {name}")
    path = ROOT.joinpath(*parts)
    if path.resolve() != path:
        raise ValueError(f"Refusing redirected path: {path}")
    return path


def restore(asset, url, args):
    name = asset["name"]
    if not name.endswith(".zip") or Path(name).name != name or "\\" in name or ":" in name:
        raise ValueError(f"Invalid archive name: {name}")
    rows = asset["files"]
    missing = {}
    for member, size, digest in rows:
        path = target(member, asset["run"])
        if path.exists() or args.verify:
            verify(path, size, digest)
        else:
            missing[member] = path, size, digest
    if not missing:
        return
    with tempfile.TemporaryDirectory(dir=ROOT, prefix=".followersim-") as tmp:
        if args.from_dir:
            archive = args.from_dir / name
        else:
            archive = Path(tmp) / name
            print(f"Downloading {name} ({asset['bytes']:,} bytes)", flush=True)
            with urllib.request.urlopen(url + name, timeout=120) as response:
                with archive.open("xb") as out:
                    shutil.copyfileobj(response, out, 1 << 20)
        verify(archive, asset["bytes"], asset["sha256"])
        with zipfile.ZipFile(archive) as z:
            if sorted(z.namelist()) != sorted(row[0] for row in rows):
                raise ValueError(f"Unexpected archive contents: {name}")
            for member, (path, size, digest) in missing.items():
                if z.getinfo(member).file_size != size:
                    raise ValueError(f"Invalid size: {member}")
                path.parent.mkdir(parents=True, exist_ok=True)
                temp = Path(tmp) / "member"
                with z.open(member) as src, temp.open("xb") as out:
                    shutil.copyfileobj(src, out, 1 << 20)
                verify(temp, size, digest)
                # Publish verified files without replacing concurrent edits.
                if os.name == "nt":
                    os.rename(temp, path)
                else:
                    os.link(temp, path)
                    temp.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", nargs="*", help="Folder names, e.g. identityRICT100")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--list", action="store_true", help="List available datasets")
    mode.add_argument("--all", action="store_true", help="Select every dataset")
    mode.add_argument("--r4", action="store_true", help="Prepare R4 only, offline")
    parser.add_argument("--verify", action="store_true", help="Check local files only")
    parser.add_argument("--from-dir", type=Path, help="Use ZIP files in this directory offline")
    args = parser.parse_args()
    manifest = json.loads((ROOT / "followersim-assets.json").read_text(encoding="utf-8"))
    assets = manifest["assets"]
    runs = {a["run"] for a in assets}
    if args.runs and (args.list or args.all or args.r4):
        parser.error("Choose either run names or a flag")
    if args.list:
        for run in sorted(runs):
            group = [a for a in assets if a["run"] == run]
            print(f"{run:30} {sum(len(a['files']) for a in group):4} files"
                  f" {sum(a['bytes'] for a in group) / 1e6:8.1f} MB")
        return
    selected = runs if args.all else set(args.runs)
    if not (selected or args.r4) or selected - runs:
        parser.error("Specify known runs or --all. Use --list for names.")
    restore_r4(args.verify)
    if args.r4:
        return
    url = f"https://github.com/{manifest['repo']}/releases/download/{manifest['tag']}/"
    total = 0
    for asset in assets:
        if asset["run"] in selected:
            restore(asset, url, args)
            total += len(asset["files"])
            print(f"OK {asset['name']}", flush=True)
    print(f"Verified {total} files in {len(selected)} datasets.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        raise SystemExit(f"Stopped. Existing files were preserved. {exc}") from exc
