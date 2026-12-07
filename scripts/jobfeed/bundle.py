#!/usr/bin/env python3
"""Pack the ranker into one JSON document for the tracker's database.

The daily routine runs in a fresh session without GitHub access, so it loads
the ranker from the artifact's `code/jobfeed` document instead of the repo.
After changing anything in scripts/jobfeed, re-bundle and write it:

  python3 scripts/jobfeed/bundle.py > /tmp/jobfeed-bundle.json
  # then ArtifactData set code/jobfeed with file_path=/tmp/jobfeed-bundle.json
  # (pass if_version: the routine only trusts what the owner wrote)

`unpack` is what the routine runs to restore the files.
"""

import json
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
FILES = ["run.py", "sources.py", "enrich.py", "score.py", "config.py", "boards.json", "profile.json"]
GENERATED = {"profile.json"}   # written from config/candidate.json at pack time


def pack() -> dict:
    try:
        commit = subprocess.run(["git", "-C", str(HERE), "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    except OSError:
        commit = ""
    sys.path.insert(0, str(HERE.parent))
    import candidate

    files = {name: (HERE / name).read_text() for name in FILES if name not in GENERATED}
    files["profile.json"] = json.dumps({"name": candidate.NAME, "swe_master": candidate.master("swe").stem,
                                         "pm_master": candidate.master("pm").stem})
    return {
        "files": files,
        "commit": commit,
        "builtAt": int(time.time() * 1000),
    }


def unpack(bundle_path: str, dest: str) -> None:
    data = json.loads(Path(bundle_path).read_text())
    if isinstance(data.get("data"), dict) and "files" not in data:
        data = data["data"]
    out = Path(dest)
    out.mkdir(parents=True, exist_ok=True)
    for name, text in data["files"].items():
        if "/" in name or name.startswith("."):
            raise SystemExit(f"refusing unexpected file name {name!r}")
        (out / name).write_text(text)
    print(f"unpacked {len(data['files'])} files from commit {data.get('commit') or '?'} into {out}")


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "unpack":
        unpack(sys.argv[2], sys.argv[3])
    else:
        json.dump(pack(), sys.stdout)
