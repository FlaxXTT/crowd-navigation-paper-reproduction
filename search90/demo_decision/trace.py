"""Trace every hero decision and run both small-obstacle signs at the same state."""
import hashlib
import json
import os
from pathlib import Path
import subprocess

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
BASE=ROOT/"search90/friction_range/build/k60000"
LOCAL=ROOT/"search90/deep/feb13-k5000-cost-radius/local.cpp"
PLANNER=ROOT/"experiment/planning.cpp"
GEN=ROOT/"search90/demo_geometry"
def rel(p):return str(p.relative_to(ROOT))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def swap(src,a,b):
    assert src.count(a)==1,a
    return src.replace(a,b)


def build():
    folder=HERE/"build";folder.mkdir(exist_ok=True)
    plan=PLANNER.read_text()+ '''
std::vector<int> audit_cuts(const std::vector<Vec>& points){return path_cuts(points);}
'''
    loc=LOCAL.read_text()+'''
double audit_ttc(const World& w,Vec p,Vec v,int& oid){
    double best=inf;oid=-1;
    if(norm2(v)<1e-15)return best;
    for(auto& e:w.edges){
        double time=Capsule(p,e).hit(v,norm2(v));
        if(time<best){best=time;oid=e.obj;}
    }
    return best;
}
'''
    cpp=swap((BASE/"sim.cpp").read_text(),"void simulate(",'#include "audit.hpp"\nvoid simulate(')
    cpp=swap(cpp,'    std::vector<Agent> agents;','''    std::vector<Agent> agents;
    auto auditdir=fs::path(std::getenv("DEMO_AUDIT_DIR"));
    std::ofstream states(auditdir/"states.csv"),attempts(auditdir/"attempts.csv"),paths(auditdir/"plans.csv");
    states<<std::setprecision(14)<<"t,x,y,ax,ay,vpx,vpy,vx,vy,tau_att,ttc_static,ttc_object,tau,SF,SA,SC,conflicts_SA_SC,last_plan\\n";
    attempts<<std::setprecision(14)<<"t,layer,status,applied\\n";
    paths<<std::setprecision(14)<<"t,path,vertices,ref,att,full_m,from_ref_m,from_att_m,cuts_full,cuts_ref,strategy,purple_x,lower_y\\n";''')
    cpp=swap(cpp,'if(t-a.last_plan+1e-9<config.cooldown*dt) return false;','''if(t-a.last_plan+1e-9<config.cooldown*dt) {
                if(a.id==0)attempts<<t<<','<<layer<<",cooldown,"<<audit_strategy(s,agents,world.rings.size())<<'\\n';
                return false;
            }''')
    cpp=swap(cpp,'            if(candidate.points.empty()) return false;','''            if(a.id==0){
                const size_t nobj=world.rings.size();
                attempts<<t<<','<<layer<<','<<(candidate.points.empty()?"no_route":"accepted")<<','<<audit_strategy(s,agents,nobj)<<'\\n';
                if(!candidate.points.empty()){
                    audit_plan_row(paths,t,"old",a.route,agents,nobj);
                    audit_plan_row(paths,t,"actual",candidate,agents,nobj);
                    for(int sign:{-1,1}){
                        Strategy only(nobj),combined=s;
                        only[2]=sign;combined[2]=sign;
                        audit_plan_row(paths,t,sign>0?"only_small_L":"only_small_R",plan(world,a.p,a.goal,scene.guide,only),agents,nobj);
                        audit_plan_row(paths,t,sign>0?"plus_small_L":"plus_small_R",plan(world,a.p,a.goal,scene.guide,combined),agents,nobj);
                    }
                }
            }
            if(candidate.points.empty()) return false;''')
    token='            auto sc=velocity_strategy(world,agents,i,z.nearby,z.next,z.tau,true);'
    cpp=swap(cpp,token,token+'''
            if(a.id==0){
                const size_t nobj=world.rings.size();int oid;
                double tauStatic=audit_ttc(world,a.p,z.pref,oid);
                states<<t<<','<<a.p.x<<','<<a.p.y<<','<<z.att.x<<','<<z.att.y<<','<<z.pref.x<<','<<z.pref.y<<','<<z.next.x<<','<<z.next.y<<','
                  <<norm(z.att-a.p)/a.speed<<','<<tauStatic<<','<<oid<<','<<z.tau<<','<<audit_strategy(z.sf,agents,nobj)<<','<<audit_strategy(z.sa,agents,nobj)<<','
                  <<audit_strategy(sc,agents,nobj)<<','<<audit_conflicts(z.sa,sc,agents,nobj)<<','<<a.last_plan<<'\\n';
            }''')
    for name,s in [("sim.cpp",cpp),("local.cpp",loc),("planning.cpp",plan)]:(folder/name).write_text(s)
    exe=folder/"sim.exe"
    args=["g++","-std=c++17","-O3","-DNDEBUG","-I.","-Iexperiment","-Iexperiment/vendor","-I"+rel(HERE),
          "-I"+rel(BASE),"-Isearch90/historical_kernel/build",*[rel(folder/n) for n in ("sim.cpp","local.cpp","planning.cpp")],"-o",rel(exe)]
    subprocess.run(args,cwd=ROOT,check=True)
    (folder/"manifest.json").write_text(json.dumps(dict(command=args,sha={
        rel(p):sha(p) for p in [exe,folder/"sim.cpp",folder/"local.cpp",folder/"planning.cpp",HERE/"audit.hpp",LOCAL,PLANNER,BASE/"sim.cpp"]}),indent=2))
    return exe


if __name__=="__main__":
    exe=build()
    out=HERE/"run"
    if not (out/"individuals.csv").exists():
        env=dict(os.environ,DEMO_AUDIT_DIR=rel(HERE))
        subprocess.run([str(exe),rel(GEN/"inputs/snapped_video/scenes/demo.scene"),"std20",rel(out)],cwd=ROOT,check=True,env=env)
    for name in ("individuals.csv","trace.csv","events.csv","frames.csv"):
        assert sha(out/name)==sha(GEN/"runs/snapped_video/selected/std20"/name),name
