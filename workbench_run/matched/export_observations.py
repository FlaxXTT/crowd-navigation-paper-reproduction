"""Read-only replay of the frozen simulator with extra stdout observations."""

import csv
import io
import os
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
SANDBOX = HERE.parent / "rerun/sandbox"
EXPERIMENT = SANDBOX / "experiment"
RAW = SANDBOX / "results/raw"
TABLES = SANDBOX / "results/tables"


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source))


def main():
    source = (EXPERIMENT / "sim.cpp").read_text(encoding="utf-8")
    # Retain every simulator calculation. Access only state already computed.
    insertions = {
        "if(!corridor) log_trace(out,scene,a,t,false);": """
            if(scene_name=="demo" && a.id==0 && !config.direct)
                for (auto p:a.route.points)
                    std::cout<<"plan,0,0,"<<p.x<<','<<p.y<<",0,0\\n";
            if(scene_name=="demo")
                std::cout<<"start,"<<a.id<<','<<t<<','<<a.p.x<<','<<a.p.y<<','<<a.dir.x<<','<<a.dir.y<<'\\n';
            """,
        "if(!corridor || tick+1==1200 || tick+1==3000) log_trace": """
            if(tick+1==limit || (arrived && !corridor))
                std::cout<<"end,"<<a.id<<','<<end<<','<<a.p.x<<','<<a.p.y<<','<<a.dir.x<<','<<a.dir.y<<'\\n';
            """,
        "auto scene=load(scene_file);": "std::cout<<std::setprecision(10);\n        ",
    }
    for token, insertion in insertions.items():
        assert source.count(token) == 1, token
        source = source.replace(token, insertion + token)
    cases = [(r["scene"], r["variant"], 1200)
             for r in read_csv(TABLES / "uturn_snapshots.csv")]
    cases += [(r["scene"], r["variant"], round(10*float(r["last_arrival"])))
              for r in read_csv(TABLES / "circle.csv")]
    cases += [("demo", r["variant"], round(10*float(r["end"])))
              for r in read_csv(TABLES / "demo.csv")]
    with tempfile.TemporaryDirectory(dir=HERE, prefix="replay_") as directory:
        work = Path(directory)
        src = work / "sim_observer.cpp"
        src.write_text(source, encoding="utf-8")
        exe = work / ("observer.exe" if os.name == "nt" else "observer")
        subprocess.run([os.environ.get("CXX", "g++"), "-std=c++17", "-O3", "-DNDEBUG",
                        "-Iexperiment", "-Iexperiment/vendor", os.path.relpath(src, SANDBOX),
                        "experiment/planning.cpp", "experiment/local.cpp", "-o",
                        os.path.relpath(exe, SANDBOX)], cwd=SANDBOX, check=True)

        def replay(case):
            scene, variant, ticks = case
            run = scene + "__" + variant
            output = work / run
            proc = subprocess.run([str(exe), f"experiment/scenes/{scene}.scene", variant,
                                   os.path.relpath(output, SANDBOX), str(ticks)],
                                  cwd=SANDBOX, check=True, capture_output=True, text=True)
            rows = list(csv.reader(io.StringIO(proc.stdout)))
            # Match all exported observation coordinates to the frozen run by agent and time.
            requested = {(int(i), round(10*float(t))) for kind,i,t,*_ in rows if kind != "plan"}
            with (RAW / run / "trace.csv").open(encoding="ascii", newline="") as stream:
                positions = {(int(r["id"]), round(10*float(r["t"]))): (float(r["x"]), float(r["y"]))
                             for r in csv.DictReader(stream)
                             if (int(r["id"]), round(10*float(r["t"]))) in requested}
            for kind,i,t,x,y,*_ in rows:
                if kind != "plan":
                    assert positions[int(i), round(10*float(t))] == (float(x), float(y)), (run,i,t)
            return [[scene,variant] + r for r in rows]

        with ThreadPoolExecutor(max_workers=4) as workers:
            groups = list(workers.map(replay, cases))
    with (HERE / "observations.csv").open("w", encoding="ascii", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["scene","variant","kind","id","t","x","y","dir_x","dir_y"])
        for group in groups:
            writer.writerows(group)


if __name__ == "__main__":
    main()
