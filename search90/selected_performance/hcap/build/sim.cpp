bool same_remaining_channel(struct Vec,struct Vec,const struct Route&,const struct Route&);
#include "model.hpp"
#include <omp.h>
#include <cstdlib>
#include <chrono>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <stdexcept>
#include <string>

namespace fs = std::filesystem;
using Clock = std::chrono::steady_clock;
constexpr double dt = 0.1;

#include "tangent.hpp"
std::ofstream damping_audit;
struct Variant {bool direct=false,flow=false,check_a=false,check_c=false,strict=false; int cooldown=0;};
Variant variant(const std::string& name) {
    if(name=="ca") return {true};
    if(name=="std") return {};
    if(name=="std20") return {false,false,false,true,false,20};
    if(name=="std05") return {false,false,false,true,false,5};
    if(name=="std01s") return {false,false,false,true,true,1};
    if(name=="streams") return {false,true};
    if(name=="streams20") return {false,true,true,false,false,20};
    if(name=="streams05") return {false,true,true,false,false,5};
    if(name=="streams01s") return {false,true,true,false,true,1};
    if(name=="complete") return {false,true,true,true,true,1};
    throw std::runtime_error("Unknown variant: "+name);
}

struct Request {int tick; Vec start,goal; double speed; bool fixed,support; std::vector<Vec> alternatives;};
struct Scene {int ticks=0; World world; Strategy guide; std::vector<Request> requests;};
Scene load(const fs::path& file) {
    std::ifstream in(file);
    in.exceptions(std::ios::failbit|std::ios::badbit);
    Scene scene;
    int nr, ng, ns;
    in >> scene.ticks >> nr >> ng >> ns;
    scene.guide.resize(nr);
    for(int obj=0;obj<nr;++obj) {
        int k; in>>k;
        std::vector<Vec> ring(k);
        for(auto& p:ring) in>>p.x>>p.y;
        for(int j=0;j<k;++j) scene.world.edges.push_back({ring[j],ring[(j+1)%k],obj});
        scene.world.rings.push_back(std::move(ring));
    }
    for(int j=0;j<ng;++j) {int obj; in>>obj;scene.guide.at(obj)=-1;}
    for(int j=0;j<ns;++j) {
        Request r;int k;
        in>>r.tick>>r.start.x>>r.start.y>>r.goal.x>>r.goal.y>>r.speed>>r.fixed>>r.support>>k;
        r.alternatives.resize(k);
        for(auto& p:r.alternatives) in>>p.x>>p.y;
        scene.requests.push_back(std::move(r));
    }
    return scene;
}

struct Output {
    std::ofstream individuals,frames,trace,events,timing;
    fs::path folder;
    Output(const fs::path& folder):folder(folder),individuals(folder/"individuals.csv"),frames(folder/"frames.csv"),
        trace(folder/"trace.csv"),events(folder/"events.csv"),timing(folder/"timing.csv") {
        for(auto* out:{&individuals,&frames,&trace,&events,&timing}) {
            out->exceptions(std::ios::failbit|std::ios::badbit);
            *out<<std::setprecision(10);
        }
        individuals<<"id,added,end,arrived,dist,slow,support,direction\n";
        frames<<"t,n,arrived,total_dist,admitted,requests_due,wall_guard,path_fail,strict_empty\n";
        trace<<"t,id,x,y,arrived,direction,support\n";
        events<<"t,id,x,y,kind,layer\n";
        timing<<"step,us_per_agent_frame\n";
    }
};
struct Step {
    Nearby nearby; Vec att,pref,adj,next,force; double tau=0;
    Strategy sf,sa;int cell=-2;const char* event=nullptr;double move_distance=0;
};
struct Totals {
    int arrived=0,wall_guard=0,path_fail=0,strict_empty=0,timed_frames=0;
    double dist=0; std::array<double,12> times{};
};

// A guard prevents a disk centre from traversing a solid boundary between sampled frames.
bool crosses(Vec p,Vec q,const Edge& e) {
    const Vec v=q-p, side=e.b-e.a;
    const double denom=cross(v,side);
    if(denom>=-1e-14) return false; // free side to solid side has cross(v,side)<0
    const double t=cross(e.a-p,side)/denom, u=cross(e.a-p,v)/denom;
    return t>=-1e-12 && t<=1 && u>=0 && u<=1;
}

int direction(const Scene& s,int id) {return s.requests[id].start.y<s.requests[id].goal.y?1:0;}
void log_trace(Output& out,const Scene& s,const Agent& a,double t,bool arrived) {
    out.trace<<t<<','<<a.id<<','<<a.p.x<<','<<a.p.y<<','<<arrived<<','<<direction(s,a.id)<<','<<a.support<<'\n';
}
void log_agent(Output& out,const Scene& s,const Agent& a,double t,bool arrived) {
    out.individuals<<a.id<<','<<a.added<<','<<t<<','<<arrived<<','<<a.dist<<','<<a.slow<<','
                   <<a.support<<','<<direction(s,a.id)<<'\n';
}

void simulate(const Scene& scene,const std::string& scene_name,Variant config,Output& out,int limit) {
    setup_planner(scene.world);
    const auto& world=scene.world;
    const bool corridor=scene_name.rfind("ut_",0)==0;
    std::vector<Agent> agents;
    size_t admitted=0,due=0;
    Totals totals;
    int final_tick=0;
    omp_set_dynamic(0);
    const char* thread_spec=std::getenv("PERF_WORKERS");
    omp_set_num_threads(thread_spec?std::stoi(thread_spec):4);
    int team_size=0;
    #pragma omp parallel
    {
        #pragma omp single
        team_size=omp_get_num_threads();
    }
    std::ofstream per_frame(out.folder/"performance_frames.csv");
    per_frame<<"tick,n,team,wall_us,stages_us\n"<<std::setprecision(12);
    for(int tick=0;tick<std::min(scene.ticks,limit);++tick) {
        const auto frame_start=Clock::now();double stage_sum=0;
        const double t=tick*dt, end=(tick+1)*dt;
        while(due<scene.requests.size() && scene.requests[due].tick<=tick) ++due;
        while(admitted<due) {
            const auto& req=scene.requests[admitted];
            Vec start=req.start;
            if(corridor) {
                auto free=[&](Vec p){return std::none_of(agents.begin(),agents.end(),[&](const Agent& a){
                    return norm2(a.p-p)<0.25;
                });};
                if(!free(start)) {
                    auto it=std::find_if(req.alternatives.begin(),req.alternatives.end(),free);
                    if(it==req.alternatives.end()) break; // retain request in FIFO
                    start=*it;
                }
            }
            Agent a; a.id=int(admitted++);a.p=start;a.goal=req.goal;a.speed=req.speed;
            a.dir=unit(a.goal-a.p);a.fixed=req.fixed;a.support=req.support;a.added=t;a.last_plan=t;
            if(!config.direct && !a.support) {
                a.route=plan(world,a.p,a.goal,scene.guide,{});
                if(a.route.points.empty()) ++totals.path_fail;
                if(a.route.points.size()>1) a.dir=unit(a.route.points[1]-a.p);
            }
            if(!corridor) log_trace(out,scene,a,t,false);
            agents.push_back(std::move(a));
        }

        const int n=int(agents.size());
        std::vector<Step> step(n);
        bool timed=corridor && tick>=500 && n>0;
        auto measure=[&](int stage,auto&& work) {
            auto before=Clock::now();work();
            if(timed){double us=std::chrono::duration<double,std::micro>(Clock::now()-before).count();totals.times[stage-1]+=us/n;stage_sum+=us;}
        };
        if(timed) ++totals.timed_frames;
        auto record=[&](const Agent& a,const char* kind,const char* layer) {
            step[&a-agents.data()].event=layer;
        };
        auto flush_events=[&]{
            for(int i=0;i<n;++i)if(step[i].event){
                const auto& a=agents[i];
                out.events<<t<<','<<a.id<<','<<a.p.x<<','<<a.p.y<<",path_change,"<<step[i].event<<'\n';
                step[i].event=nullptr;
            }
        };
        auto alternate=[&](Agent& a,Vec att,const Strategy& s,const char* layer) {
            if(t-a.last_plan+1e-9<config.cooldown*dt) return false;
            Route candidate=plan_located(world,a.p,a.goal,scene.guide,s,step[&a-agents.data()].cell);
            if(candidate.points.empty()) return false;
            // All named configurations set W to positive infinity.
            if(same_remaining_channel(a.p,att,a.route,candidate)) return true;
            a.route=std::move(candidate);a.last_plan=t;
            record(a,"path_change",layer);
            return true;
        };
        measure(1,[&]{index_agents(agents);});
        measure(2,[&]{
            _Pragma("omp parallel for schedule(static)")
            for(int i=0;i<n;++i)step[i].cell=locate_frame_agent(agents[i].p);});
        measure(3,[&]{resize_visibility(world,n);
            _Pragma("omp parallel for schedule(static)")
            for(int i=0;i<n;++i)compute_visibility(world,agents,i);
        });
        measure(4,[&]{
            _Pragma("omp parallel for schedule(static)")
            for(int i=0;i<n;++i) if(!agents[i].fixed) step[i].nearby=perceive(world,agents,i);});
        measure(5,[&]{
            _Pragma("omp parallel for schedule(static)")
            for(int i=0;i<n;++i) {
            auto& a=agents[i];auto& z=step[i];
            if(a.fixed) continue;
            z.att=a.goal;
            if(!config.direct && !a.support) {
                bool valid=!a.route.points.empty();
                if(valid) z.att=attract(world,a.route,a.p);
                if((valid && a.route.att<=a.route.ref+1e-9) || (!valid && t-a.last_plan>=1-1e-9)) {
                    a.route=plan_located(world,a.p,a.goal,scene.guide,{},step[i].cell);a.last_plan=t;
                    if(!a.route.points.empty()) {
                        record(a,"path_change","follow");z.att=attract(world,a.route,a.p);
                    } else {
                        _Pragma("omp atomic update")
                        ++totals.path_fail;
                    }
                }
                if(a.route.points.empty()) z.att=a.p;
            }
            z.pref=unit(z.att-a.p)*a.speed;
            z.tau=horizon(a,z.nearby,z.pref,z.att);
        }flush_events();});
        measure(6,[&]{
            _Pragma("omp parallel for schedule(static)")
            for(int i=0;i<n;++i) if(!agents[i].fixed && !agents[i].support && !config.direct)
            step[i].sf=velocity_strategy(world,agents,i,step[i].nearby,step[i].pref,step[i].tau,false);});
        measure(7,[&]{
            _Pragma("omp parallel for schedule(static)")
            for(int i=0;i<n;++i) {
            auto& z=step[i];z.adj=config.flow && !agents[i].support?streams(agents,i,z.nearby,z.pref):z.pref;
        }});
        measure(8,[&]{
            _Pragma("omp parallel for schedule(static)")
            for(int i=0;i<n;++i) {
            auto& a=agents[i];auto& z=step[i];
            if(a.fixed || a.support || config.direct) continue;
            z.sa=velocity_strategy(world,agents,i,z.nearby,z.adj,z.tau,true);
            if(config.check_a && !consistent(z.sa,z.sf) && !alternate(a,z.att,z.sa,"A") && config.strict) {
                z.adj=z.pref;z.sa=velocity_strategy(world,agents,i,z.nearby,z.adj,z.tau,true);
            }
        }flush_events();});
        measure(9,[&]{
            _Pragma("omp parallel for schedule(static)")
            for(int i=0;i<n;++i) if(!agents[i].fixed && norm2(step[i].adj)>1e-18)
            step[i].next=avoid(world,agents,i,step[i].nearby,step[i].adj,step[i].tau,nullptr).v;});
        measure(10,[&]{
            _Pragma("omp parallel for schedule(static)")
            for(int i=0;i<n;++i) {
            auto& a=agents[i];auto& z=step[i];
            if(a.fixed || a.support || config.direct) continue;
            auto sc=velocity_strategy(world,agents,i,z.nearby,z.next,z.tau,true);
            if(config.check_c && !consistent(sc,z.sa) && !alternate(a,z.att,sc,"C") && config.strict) {
                auto constrained=avoid(world,agents,i,z.nearby,z.adj,z.tau,&z.sa);
                if(!constrained.found){
                    _Pragma("omp atomic update")
                    ++totals.strict_empty;
                }
                z.next=constrained.found?constrained.v:Vec{};
            }
        }flush_events();});
        measure(11,[&]{
            _Pragma("omp parallel for schedule(static)")
            for(int i=0;i<n;++i) if(!agents[i].fixed) step[i].force=contact(agents,i,step[i].nearby);});
        measure(12,[&]{
          std::vector<Vec> prediction(n);
          _Pragma("omp parallel for schedule(static)")
          for(int i=0;i<n;++i)if(!agents[i].fixed){
            const auto& a=agents[i];const auto& z=step[i];
            prediction[i]=a.v+((z.next-a.v)/0.25+z.force/80.0)*dt;
          }
          const auto links=friction::collect(agents,step,dt);
          const auto audit=friction::solve_capped(prediction,links);
          double vmax=0.;for(auto v:prediction)vmax=std::max(vmax,norm(v));
          damping_audit<<end<<','<<vmax<<','<<audit.contacts<<','<<audit.iterations<<','<<audit.residual<<','<<audit.before<<','<<audit.after<<'\n';
          if(vmax>8)throw std::runtime_error("8 m/s velocity guard");
          _Pragma("omp parallel for schedule(static)")
          for(int i=0;i<n;++i) {
            auto& a=agents[i];auto& z=step[i];
            if(a.fixed) continue;
            a.v=prediction[i];
            Vec q=a.p+a.v*dt;
            if(std::any_of(z.nearby.edges.begin(),z.nearby.edges.end(),[&](const Edge& edge){return crosses(a.p,q,edge);})) {
                q=a.p;a.v={};
                _Pragma("omp atomic update")
                ++totals.wall_guard;
            }
            a.dir=unit(a.dir+(unit(z.next)-a.dir)*(dt/0.25));
            double distance=norm(q-a.p);
            if(!std::isfinite(distance)) throw std::runtime_error("Non-finite motion");
            step[i].move_distance=distance;a.dist+=distance;a.p=q;
            if(norm2(a.v)<0.25) a.slow+=dt;
        }for(const auto& item:step)totals.dist+=item.move_distance;});
        bool demo_done=false;
        auto finished=[&](const Agent& a){return !a.fixed && norm2(a.p-a.goal)<=0.25;};
        for(auto& a:agents) {
            bool arrived=finished(a);
            if(!corridor || tick+1==1200 || tick+1==3000) log_trace(out,scene,a,end,arrived);
            if(arrived) {log_agent(out,scene,a,end,true);++totals.arrived;if(a.id==0) demo_done=true;}
        }
        agents.erase(std::remove_if(agents.begin(),agents.end(),finished),agents.end());
        out.frames<<end<<','<<agents.size()<<','<<totals.arrived<<','<<totals.dist<<','<<admitted<<','<<due
                  <<','<<totals.wall_guard<<','<<totals.path_fail<<','<<totals.strict_empty<<'\n';
        if(timed)per_frame<<tick<<','<<n<<','<<team_size<<','<<std::chrono::duration<double,std::micro>(Clock::now()-frame_start).count()<<','<<stage_sum<<'\n';
        final_tick=tick+1;
        if(!corridor && ((admitted==scene.requests.size() && agents.empty()) || (scene_name=="demo" && demo_done))) break;
    }
    for(const auto& a:agents) log_agent(out,scene,a,final_tick*dt,false);
    for(int stage=1;stage<=12;++stage) {
        out.timing<<stage<<',';
        if(totals.timed_frames>0) out.timing<<totals.times[stage-1]/totals.timed_frames;
        out.timing<<'\n';
    }
}

int main(int argc,char** argv) {
    try {
        if(argc<4 || argc>5) throw std::runtime_error("sim SCENE_FILE VARIANT NEW_OUTPUT_DIR [MAX_TICKS]");
        fs::path scene_file=argv[1], folder=argv[3];
        if(fs::exists(folder) && !fs::is_empty(folder)) throw std::runtime_error("Output directory must be empty");
        fs::create_directories(folder);
        auto scene=load(scene_file);
        Output out(folder); damping_audit.open(folder/"damping.csv"); damping_audit<<std::setprecision(14)<<"t,max_speed,contacts,iterations,residual,energy_before,energy_after\n";
        simulate(scene,scene_file.stem().string(),variant(argv[2]),out,argc==5?std::stoi(argv[4]):scene.ticks);
    } catch(const std::exception& e) {std::cerr<<e.what()<<'\n';return 1;}
}
