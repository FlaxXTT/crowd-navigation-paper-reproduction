"""Run protocol.md from verified local sources. Requires Python 3.11+ and frozen g++."""

import argparse
import csv
import hashlib
import json
import os
import platform
import runpy
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OLD = 20201203
NEW = (31001, 31002, 31003, 31004, 31005)
VARIANTS = ("std", "std20", "std05", "std01s", "streams", "streams20", "streams05",
            "streams01s", "complete")
BASE = {v: ("streams" if v.startswith("streams") else "std")
        for v in VARIANTS if v not in ("std", "streams")}
LOGS = ("events.csv", "frames.csv", "individuals.csv", "trace.csv", "timing.csv")


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def rel(path):
    return str(path.relative_to(ROOT))


def old_path(variant):
    return ROOT / "runs/blind/raw" / ("ut_one__" + variant)


def verify(path, expected):
    actual = sha(path)
    if actual != expected:
        raise ValueError(f"SHA-256 mismatch: {path}, {actual} != {expected}")
    return actual


def prepare():
    receipt = read_json(ROOT / "freeze/blind.json")["files"]
    frozen_record = old_path("std") / "run.json"
    verify(frozen_record, receipt[frozen_record.relative_to(ROOT).as_posix()])
    signature = read_json(frozen_record)["inputs"]
    sources = signature["sources_sha256"]
    for key, expected in sources.items():
        if receipt[key] != expected:
            raise ValueError(key)
        verify(ROOT / key, expected)
    for key in ("experiment/run.py", "experiment/metrics.md", "experiment/scenes/ut_one.scene",
                "experiment/scenes/ut_one.json", "runs/blind/tables/table1_ut_one.csv"):
        verify(ROOT / key, receipt[key])
    for variant in VARIANTS:
        folder = old_path(variant)
        for name in ("run.json", *LOGS):
            path = folder / name
            verify(path, receipt[path.relative_to(ROOT).as_posix()])

    modules = runpy.run_path(str(ROOT / "experiment/scenes.py"))
    generate = modules["uturn"]
    write = modules["write_scene"]
    original = ROOT / "experiment/scenes/ut_one.scene"
    frozen_rows = original.read_text(encoding="ascii").splitlines()
    header_end = 2 + int(frozen_rows[0].split()[1])
    def structure(rows):
        return rows[:header_end], [[r.split()[i] for i in (0, 6, 7, 8)] for r in rows[header_end:]]

    scenes = {}
    for seed in (OLD, *NEW):
        seed_dir = HERE / "inputs" / str(seed)
        seed_dir.mkdir(exist_ok=True, parents=True)
        generate.__globals__["SEED"] = seed
        write.__globals__["HERE"] = seed_dir
        write("ut_one", generate(False, False))
        scene = seed_dir / "scenes/ut_one.scene"
        verify(scene.with_suffix(".json"), receipt["experiment/scenes/ut_one.json"])
        if seed == OLD:
            verify(scene, signature["input_sha256"])
        if structure(scene.read_text(encoding="ascii").splitlines()) != structure(frozen_rows):
            raise ValueError(f"Geometry, guidance, schedule or request structure changed: {seed}")
        scenes[seed] = scene
    if len({sha(scene) for scene in scenes.values()}) != len(scenes):
        raise ValueError("Expected unique request streams")

    binary = HERE / "sim.exe"
    command = [*signature["build_command"][:-1], rel(binary)]
    compiler = subprocess.check_output([command[0], "--version"], text=True).splitlines()[0]
    if compiler != signature["compiler"]:
        raise ValueError(f"Compiler differs: {compiler}")
    manifest = HERE / "provenance.json"
    if manifest.exists():
        previous = read_json(manifest)
        verify(binary, previous["binary_sha256"])
        if previous["sources_sha256"] != sources or previous["compile_command"] != command:
            raise ValueError("Binary provenance no longer matches frozen sources or command")
    else:
        subprocess.run(command, cwd=ROOT, check=True)
    save_json(manifest, dict(protocol_sha256=sha(HERE / "protocol.md"), runner_sha256=sha(Path(__file__)),
                            sources_sha256=sources, compiler=compiler, compile_command=command,
                            binary_sha256=sha(binary), python=sys.version, platform=platform.platform(),
                            input_sha256={seed: sha(scene) for seed, scene in scenes.items()},
                            receipt_sha256=sha(ROOT / "freeze/blind.json")))
    return binary, scenes


def run(binary, scenes, seed, variant):
    directory = HERE / "raw" / str(seed)
    directory.mkdir(parents=True, exist_ok=True)
    final = directory / variant
    if final.exists():
        record = read_json(final / "run.json")
        verify(scenes[seed], record["input_sha256"])
        verify(binary, record["binary_sha256"])
        for name in LOGS:
            verify(final / name, record["outputs"][name])
    else:
        temporary = Path(tempfile.mkdtemp(prefix=variant + ".", dir=directory))
        command = [rel(binary), rel(scenes[seed]), variant, rel(temporary)]
        subprocess.run(command, cwd=ROOT, check=True)
        hashes = {name: sha(temporary / name) for name in LOGS}
        record = dict(seed=seed, variant=variant, cmd=command, cwd="project root",
                      input_sha256=sha(scenes[seed]), binary_sha256=sha(binary), outputs=hashes)
        save_json(temporary / "run.json", record)
        temporary.rename(final)
    if seed == OLD:
        for name in LOGS:
            if name != "timing.csv":
                verify(final / name, sha(old_path(variant) / name))
    print(f"{seed} {variant} verified", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=10)
    args = parser.parse_args()
    os.chdir(ROOT)
    binary, scenes = prepare()
    run(binary, scenes, OLD, "std")
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        tasks = [pool.submit(run, binary, scenes, seed, variant) for seed in NEW for variant in VARIANTS]
        for task in as_completed(tasks):
            task.result()


if __name__ == "__main__":
    main()
