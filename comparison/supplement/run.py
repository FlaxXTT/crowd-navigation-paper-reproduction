"""Post-unblinding Circle extension and single-branch Demo ablation."""

import argparse
import csv
import difflib
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from zipfile import ZipFile


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
NAMES = {
    "ca": "CA-Only", "std": "Standard", "std20": "Standard+2.0",
    "std05": "Standard+0.5", "std01s": "Standard+0.1+Strict", "streams": "Streams",
    "streams20": "Streams+2.0", "streams05": "Streams+0.5",
    "streams01s": "Streams+0.1+Strict", "complete": "Complete+Strict",
}
FROZEN_CIRCLE = {"ca", "std", "std05"}
CSV_FILES = ("individuals.csv", "events.csv", "frames.csv", "trace.csv", "timing.csv")
FALLBACK = b"        if (c.cells.empty()) c=search(a,b,guide,target,true);"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def records(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def table(path, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def extract_verified(archive, expected, name, work):
    data = archive.read(name)
    require(digest(data) == expected[name], f"Frozen file mismatch: {name}")
    destination = work / name
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(data)


def circle_summary(folder, variant, origin):
    people = records(folder / "individuals.csv")
    end = records(folder / "frames.csv")[-1]
    arrivals = [float(p["end"]) for p in people if p["arrived"] == "1"]
    remaining = len(people) - len(arrivals)
    require(len(people) == len({p["id"] for p in people}) == int(end["admitted"]) == 80
            and all(p["support"] == "0" and p["added"] == "0" for p in people),
            f"Inconsistent Circle input population: {variant}")
    require(remaining == int(end["n"]) and len(arrivals) == int(end["arrived"])
            and (float(end["t"]) == 180 or remaining == 0), f"Circle endpoint: {variant}")
    require(all(p["end"] == end["t"] for p in people if p["arrived"] == "0"),
            f"Circle censoring times: {variant}")
    return dict(variant=variant, name=NAMES[variant], origin=origin, admitted=len(people),
                arrived=len(arrivals), remaining=remaining, last_observed_arrival_s=max(arrivals, default=None),
                observed_end_s=float(end["t"]))


def demo_summary(folder, condition):
    people = records(folder / "individuals.csv")
    (main,) = [p for p in people if p["support"] == "0"]
    identity = main["id"]
    changes = [dict(condition=condition, **r) for r in records(folder / "events.csv")
               if r["id"] == identity and r["kind"] == "path_change"]
    last = [r for r in records(folder / "trace.csv") if r["id"] == identity][-1]
    require(main["end"] == last["t"] and main["arrived"] == last["arrived"],
            f"Inconsistent Demo endpoint: {condition}")
    duration = float(main["end"]) - float(main["added"])
    summary = dict(condition=condition, id=identity, added_s=main["added"], end_s=main["end"],
                   arrived=main["arrived"], dist_m=main["dist"], observed_time_s=duration,
                   avg_speed_m_s=float(main["dist"])/duration, slow_s=main["slow"],
                   last_x_m=last["x"], last_y_m=last["y"], path_changes=len(changes))
    return summary, changes


def run(output):
    receipt_path = ROOT / "freeze/blind.json"
    archive_path = ROOT / "freeze/blind.zip"
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    require(sha(archive_path) == receipt["zip_sha256"], "Frozen archive digest mismatch")
    expected = receipt["files"]
    compiler = os.environ.get("CXX", "g++")
    version = subprocess.check_output([compiler, "--version"], text=True).splitlines()[0]
    manifest = dict(phase="post-unblinding", started_utc=timestamp(), freeze_zip_sha256=receipt["zip_sha256"],
                    freeze_receipt_sha256=sha(receipt_path), platform=platform.platform(), python=sys.version,
                    program_sha256=sha(Path(__file__)), compiler_version=version, commands=[],
                    working_directory="fresh temporary directory; scene and output arguments relative to it")
    new_circle = [v for v in NAMES if v not in FROZEN_CIRCLE]
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        raise FileExistsError(f"Choose a new output directory: {output}")
    with tempfile.TemporaryDirectory(prefix="circle_demo_") as temp, \
            tempfile.TemporaryDirectory(prefix="supplement_stage_", dir=output.parent) as stage:
        work, result = Path(temp), Path(stage) / "result"
        manifest["working_directory_at_execution"] = str(work)
        result.mkdir()
        with ZipFile(archive_path) as archive:
            ref = "runs/blind/raw/demo__std20/run.json"
            extract_verified(archive, expected, ref, work)
            inputs = json.loads((work / ref).read_text(encoding="utf-8"))["inputs"]
            sources = inputs["sources_sha256"]
            for name, h in sources.items():
                require(expected[name] == h, f"Source receipt mismatch: {name}")
                extract_verified(archive, expected, name, work)
            scenes = [f"experiment/scenes/{s}.scene" for s in ("circle", "demo")]
            for name in scenes:
                extract_verified(archive, expected, name, work)
                require((work / name).read_text().split()[0] == "1800", f"Scene limit: {name}")
            for variant in FROZEN_CIRCLE:
                for file in ("individuals.csv", "frames.csv"):
                    extract_verified(archive, expected, f"runs/blind/raw/circle__{variant}/{file}", work)
            manifest.update(frozen_sources_sha256=sources, scene_sha256={p: expected[p] for p in scenes},
                            frozen_compiler=inputs["compiler"])

        exe = "sim.exe" if os.name == "nt" else "sim"
        compile_cmd = [compiler, "-std=c++17", "-O3", "-DNDEBUG", "-Iexperiment/vendor",
                       "experiment/sim.cpp", "experiment/planning.cpp", "experiment/local.cpp", "-o", exe]

        def execute(argv, description):
            before = timestamp()
            subprocess.run(argv, check=True, cwd=work)
            manifest["commands"].append(dict(description=description, argv=argv, started_utc=before,
                                             ended_utc=timestamp()))

        def simulate(scene, variant, target):
            execute([str(work / exe), f"experiment/scenes/{scene}.scene", variant, f"raw/{target}"], target)

        execute(compile_cmd, "compile frozen source")
        manifest["frozen_build_sha256"] = sha(work / exe)
        for v in new_circle:
            simulate("circle", v, f"circle__{v}")
        simulate("demo", "std20", "demo__frozen_replay")
        replay_hashes = {}
        for file in CSV_FILES:
            actual = sha(work / "raw/demo__frozen_replay" / file)
            require(actual == expected[f"runs/blind/raw/demo__std20/{file}"], f"Demo replay differs: {file}")
            replay_hashes[file] = actual
        manifest["demo_replay_matches_frozen_sha256"] = replay_hashes

        planner = work / "experiment/planning.cpp"
        orig = planner.read_bytes()
        lines = orig.splitlines(keepends=True)
        require(sum(line.rstrip(b"\r\n") == FALLBACK for line in lines) == 1, "Expected one fallback call")
        modified = b"".join(line for line in lines if line.rstrip(b"\r\n") != FALLBACK)
        planner.write_bytes(modified)
        changed = [name for name, h in sources.items() if sha(work / name) != h]
        require(changed == ["experiment/planning.cpp"], "Unexpected source differences")
        diff = difflib.unified_diff(orig.decode().splitlines(True), modified.decode().splitlines(True),
                                    "a/experiment/planning.cpp", "b/experiment/planning.cpp")
        (result / "disable_fallback.patch").write_bytes("".join(diff).encode())
        manifest["changed_source"] = dict(path=changed[0], before_sha256=digest(orig),
                                          after_sha256=sha(planner), patch_sha256=sha(result / "disable_fallback.patch"))
        execute(compile_cmd, "compile with single fallback call removed")
        manifest["ablated_build_sha256"] = sha(work / exe)
        simulate("demo", "std20", "demo__no_fallback")

        circle_rows = []
        for variant in NAMES:
            frozen = variant in FROZEN_CIRCLE
            folder = work / ("runs/blind/raw" if frozen else "raw") / f"circle__{variant}"
            circle_rows.append(circle_summary(folder, variant, "frozen_blind" if frozen else "post_unblinding"))
        table(result / "circle.csv", circle_rows)
        demos, events = [], []
        for condition in ("frozen_replay", "no_fallback"):
            data, changes = demo_summary(work / "raw" / f"demo__{condition}", condition)
            demos.append(data)
            events.extend(changes)
        table(result / "demo.csv", demos)
        table(result / "demo_events.csv", events)
        shutil.copytree(work / "raw", result / "raw")
        raw = sorted((result / "raw").glob("*/*.csv"))
        require(len(raw) == 9 * len(CSV_FILES), "Incomplete raw files")
        manifest["raw_sha256"] = {p.relative_to(result).as_posix(): sha(p) for p in raw}
        manifest["table_sha256"] = {p.name: sha(p) for p in sorted(result.glob("*.csv"))}
        manifest["finished_utc"] = timestamp()
        (result / "run.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        result.rename(output)
        print(f"Completed seven unguided Circle cases and two Demo cases in {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=HERE / "results", help="a new output directory")
    run(parser.parse_args().output.resolve())
