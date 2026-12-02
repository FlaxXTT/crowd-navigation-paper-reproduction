"""Rebuild a sealed crowd simulation, freeze new evidence, then compare it."""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MOTION = ("individuals.csv", "frames.csv", "trace.csv", "events.csv")
JOBS = 8


def now():
    return datetime.now(timezone.utc).isoformat()


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def save(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def same_bytes(path, archive, member):
    with path.open("rb") as new, archive.open(member) as old:
        while True:
            a, b = new.read(1 << 20), old.read(1 << 20)
            if a != b:
                return False
            if not a:
                return True


def run(dest):
    source = dest / "sandbox"
    source.mkdir(parents=True, exist_ok=False)
    out = source / "results"
    raw = out / "raw"
    logs = dest / "logs"
    logs.mkdir()
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", MPLBACKEND="Agg",
               MPLCONFIGDIR=str(dest / "mpl-cache"), PYTHONIOENCODING="utf-8",
               OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")

    def event(message):
        with (logs / "execution.log").open("a", encoding="utf-8") as f:
            print(now(), message, file=f)
        print(message, flush=True)

    def command(label, args, accepted=False):
        logfile = logs / (label + ".log")
        event(f"{label} start {subprocess.list2cmdline(args)}")
        with logfile.open("wb") as f:
            result = subprocess.run(args, cwd=source, env=env, stdout=f, stderr=subprocess.STDOUT)
        event(f"{label} exit {result.returncode}")
        if result.returncode and not accepted:
            raise RuntimeError(f"{label} exited {result.returncode}. See {logfile}")
        return result.returncode

    started = now()
    receipt_path = ROOT / "freeze/blind.json"
    archive_path = ROOT / "freeze/blind.zip"
    receipt = json.loads(receipt_path.read_text("utf-8"))
    if sha(archive_path) != receipt["zip_sha256"] or sha(ROOT / "paper.pdf") != receipt["paper_sha256"]:
        raise ValueError("Sealed ZIP or PDF differs from receipt")
    with ZipFile(archive_path) as sealed:
        if len(sealed.namelist()) != len(receipt["files"]) or set(sealed.namelist()) != set(receipt["files"]):
            raise ValueError("Inventory mismatch")
        for name, digest in receipt["files"].items():
            with sealed.open(name) as f:
                if hashlib.file_digest(f, "sha256").hexdigest() != digest:
                    raise ValueError(f"Sealed member mismatch {name}")
            if name.startswith(("blind/", "experiment/")) and not name.startswith("experiment/scenes/"):
                p = (source / name).resolve()
                if not p.is_relative_to(source):
                    raise ValueError(name)
                p.parent.mkdir(parents=True, exist_ok=True)
                with sealed.open(name) as src, p.open("xb") as file:
                    shutil.copyfileobj(src, file)
    event(f"Sealed ZIP, paper hash and {len(receipt['files'])} members verified")
    command("scenes", [sys.executable, "experiment/scenes.py"])
    scene_members = {n: h for n, h in receipt["files"].items() if n.startswith("experiment/scenes/")}
    if not scene_members or any(sha(source / n) != h for n, h in scene_members.items()):
        raise ValueError("Regenerated scene inputs differ")
    event(f"{len(scene_members)} regenerated scene files verified")
    cases = runpy.run_path(str(source / "experiment/run.py"))["CASES"]
    pairs = [(s, v) for s, variants in cases.items() for v in variants]
    if len(pairs) != 37:
        raise ValueError("Unexpected registered experiment size")
    attempts = {f"{s}__{v}": 1 for s, v in pairs}
    base = [sys.executable, "experiment/run.py", "--output", "results/raw", "--jobs", str(JOBS)]
    rc = command("simulation", base, accepted=True)
    if rc:
        if not any(raw.glob("*")):
            raise RuntimeError("Build or preparation failed before any simulation output was created")
        for s, v in pairs:
            key = f"{s}__{v}"
            if not (raw / key / "run.json").is_file():
                attempts[key] += 1
                command("retry_" + key, [*base, "--scene", s, "--variant", v], accepted=True)
    completed = [n for n in attempts if (raw / n / "run.json").exists()]
    save(dest / "attempts.json", {n: {"attempts": a, "completed": n in completed}
                                  for n, a in attempts.items()})
    if len(completed) != len(pairs):
        raise RuntimeError("Incomplete after technical retry budget; see attempts.json")
    command("summary", [sys.executable, "experiment/summarize.py", "--input", "results/raw",
                        "--output", "results"])
    command("verification", [sys.executable, "experiment/verify.py", "--run", "results"])
    verification = json.loads((out / "verification.json").read_text("utf-8"))
    if len(verification) != len(pairs) or not all(all(r["checks"].values()) for r in verification):
        raise ValueError("Formal validation failed")
    manifest = {p.relative_to(out).as_posix(): sha(p) for p in sorted(out.rglob("*")) if p.is_file()}
    cutoff = now()
    save(dest / "new_freeze.json", {"frozen_utc": cutoff, "files": manifest})
    event(f"Frozen {len(manifest)} fresh result files; original-result comparison begins")
    rows, tables = [], {}
    geometry_failures = sum(r["sampled_centres_outside"] for r in verification)
    with ZipFile(archive_path) as sealed:
        for case in completed:
            folder = raw / case
            motion = [same_bytes(folder / n, sealed, f"runs/blind/raw/{case}/{n}") for n in MOTION]
            timing = same_bytes(folder / "timing.csv", sealed, f"runs/blind/raw/{case}/timing.csv")
            rows.append(dict(case=case, completed=True, attempts=attempts[case], motion_matches=sum(motion),
                             differing_motion=[n for n, match in zip(MOTION, motion) if not match],
                             timing_matches=timing))
        for table in sorted((out / "tables").glob("*.csv")):
            tables[table.name] = same_bytes(table, sealed, "runs/blind/tables/" + table.name)
    total_matches = sum(r["motion_matches"] for r in rows)
    timing_matches = sum(r["timing_matches"] for r in rows)
    deterministic_tables = {k: v for k, v in tables.items() if k != "figure10_timing.csv"}
    timing = list(csv.DictReader((out / "tables/figure10_timing.csv").open(encoding="utf-8-sig")))
    subtotals = [float(r["measured_subtotal_us"]) for r in timing if r.get("measured_subtotal_us")]
    ci_pass = (total_matches == len(completed)*len(MOTION) and all(deterministic_tables.values())
               and geometry_failures == 0)
    evidence = dict(started_utc=started, new_results_frozen_utc=cutoff, comparison_finished_utc=now(),
                    receipt_sha256=sha(receipt_path), zip_sha256=receipt["zip_sha256"],
                    protocol_sha256=sha(HERE / "protocol.md"), replay_script_sha256=sha(Path(__file__)),
                    sealed_members_verified=len(receipt["files"]), regenerated_scene_files=len(scene_members),
                    fresh_manifest_sha256=sha(dest / "new_freeze.json"), scenario_seed=20201203,
                    jobs=JOBS, simulation_budget=len(pairs), registered=len(pairs), completed=len(completed),
                    technical_retries=sum(attempts.values())-len(pairs), motion_byte_matches=total_matches,
                    motion_files=len(rows)*len(MOTION), timing_byte_matches=timing_matches,
                    formal_validation_passed=len(verification), sampled_centres_outside=geometry_failures,
                    tables_byte_matches=tables, timing_measured_subtotal_us_range=(
                        [min(subtotals), max(subtotals)] if subtotals else None),
                    timing_scope="UTurn one-way excluding CA; wall clock, steps 2 and 3 not recorded",
                    ci_pass=ci_pass, cases=rows)
    save(dest / "evidence.json", evidence)
    lines = ["# 冻结实现的全量重执行", "",
             f"从独立目录重新生成 {len(scene_members)} 份场景文件，编译冻结源码，在种子 20201203 下以 {JOBS} 个进程运行全部 {len(pairs)} 个配置。实际完成 {len(completed)} 个，技术重试 {evidence['technical_retries']} 次。",
             "", f"仿真与统计输出于 {cutoff}（UTC）冻结，之后才逐字节读取并比较首次产物。四种运动 CSV 共 {total_matches}/{len(rows)*len(MOTION)} 份逐字节相同。非计时汇总表共有 {sum(deterministic_tables.values())}/{len(deterministic_tables)} 份逐字节相同。正式验证通过 {len(verification)}/{len(pairs)}，抽样中心越界记录 {geometry_failures} 条。",
             "", f"计时 CSV 有 {timing_matches}/{len(rows)} 份相同。单向 UTurn 的已计时步骤小计范围为 {min(subtotals):.3f}–{max(subtotals):.3f} µs/(agent·frame)。步骤 2 和 3 缺测。墙钟耗时受并发负载和机器影响，无法从本轮估算性能稳定性。",
             "", "该轮检验同一实现与固定输入的重执行可重复性。每个配置仅一个种子，实验无法衡量跨种子稳定性，也无法单凭与首次数据一致来认定原论文得到独立验证。",
             "", "逐配置状态和所有表的对比结果见 `evidence.json`，原始与派生输出清单在 `new_freeze.json`。正式核验明细在 `sandbox/results/verification.json`，重算的表和图在同级 `tables/`、`figures/`，执行记录在 `logs/`。",
             "", "CI 命令（仓库根目录，新试验名）为 `python workbench_run/rerun/replay.py --trial ci-002`。"]
    (dest / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    event(f"Final evidence written. CI pass {ci_pass}")
    if not ci_pass:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trial", help="Unused trial directory name below this script")
    trial = parser.parse_args().trial
    if trial and not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,60}", trial):
        parser.error("Invalid trial directory name")
    dest = HERE / trial if trial else HERE
    if trial:
        dest.mkdir(exist_ok=False)
    run(dest)
