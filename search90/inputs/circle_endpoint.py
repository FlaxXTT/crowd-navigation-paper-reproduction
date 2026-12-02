"""Cross the video-scale 0.15 m arrival tolerance with two Circle lifecycles."""
import concurrent.futures
import csv
from circle_retain import HERE,ROOT,build
from execute_case import launch


def prepare(mode):
    folder=HERE/("endpoint_"+mode)
    build(.15,mode=="fixed",folder)
    return mode,folder/"sim.exe"


def run(case):
    mode,exe,m,scene,v=case
    src=HERE/"71001"/m/"scenes"/(scene+".scene")
    out=HERE/"71001"/"endpoint_015"/mode/m/(scene+"__"+v)
    launch(exe,src,v,out,ROOT)
    with (out/"individuals.csv").open() as f:
        agents=list(csv.DictReader(f))
    assert len(agents)==80 and len({r["id"] for r in agents})==80
    times=[float(r["end"]) for r in agents if r["arrived"]=="1"]
    return [m,scene,v,mode,0.15,len(times),max(times,default=None)]


if __name__=="__main__":
    cases=[]
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        for mode,exe in pool.map(prepare,("fixed","remove")):
            for m in ("aligned","pixels"):
                cases.extend((mode,exe,m,"circle",v) for v in ("ca","std","std05","std20","std01s","streams20","streams05","streams01s","complete"))
                cases.append((mode,exe,m,"circle_guide","std"))
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        rows=list(pool.map(run,cases))
    with (HERE/"circle_endpoint.csv").open("w",newline="") as f:
        w=csv.writer(f)
        w.writerow(["model","scene","variant","lifecycle","tol_m","arrived","last_recorded_arrival_s"])
        w.writerows(rows)
