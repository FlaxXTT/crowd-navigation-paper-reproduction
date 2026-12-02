"""Rebuild and re-run the post-unblinding supplement, then check the data byte for byte."""

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
import subprocess
import sys
import tempfile


HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    first = json.loads((RESULTS / "run.json").read_text(encoding="utf-8"))
    if sha(HERE / "run.py") != first["program_sha256"]:
        raise ValueError("Runner has changed since the supplement was produced")
    files = {**first["raw_sha256"], **first["table_sha256"],
             "disable_fallback.patch": first["changed_source"]["patch_sha256"]}
    with tempfile.TemporaryDirectory(prefix="repeat_", dir=HERE) as directory:
        copy = Path(directory) / "results"
        subprocess.run([sys.executable, "-B", str(HERE / "run.py"), "--output", str(copy)], check=True)
        for filename, expected in files.items():
            if sha(RESULTS / filename) != expected or sha(copy / filename) != expected:
                raise ValueError(f"Mismatch in {filename}")
        second = json.loads((copy / "run.json").read_text(encoding="utf-8"))
        if first["changed_source"] != second["changed_source"]:
            raise ValueError("Ablation patch differs")
        check = dict(phase="post-unblinding", checked_utc=datetime.now(timezone.utc).isoformat(),
                     reference_manifest_sha256=sha(RESULTS / "run.json"),
                     repeat_started_utc=second["started_utc"], repeat_finished_utc=second["finished_utc"],
                     repeat_compiler=second["compiler_version"], raw_files_identical=len(first["raw_sha256"]),
                     derived_tables_identical=len(first["table_sha256"]), patch_identical=True,
                     sha256=files)
        print(json.dumps(check, indent=2), flush=True)
        (HERE / "verification.json").write_text(json.dumps(check, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
