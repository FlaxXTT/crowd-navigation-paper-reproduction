#include "model.hpp"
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
std::ofstream damping_audit, speed_audit, orbit_log, route_log;
void write_route_check(std::ostream&,const World&,Vec,Vec,const Strategy&,const Strategy&,const Route&);
struct Transfer { int frames=0, low_adjusted=0, low_command=0, low_actual=0, low_both=0; };
std::vector<Transfer> transfer;
struct Walking {double distance=0,rho=0,individual=0,flow=0;int decisions=0;};
std::vector<Walking> walking;
std::ofstream walking_csv;
void stream_observation(int id,double rho,double individual,double flow){
    auto& w=walking.at(id);++w.decisions;
    w.rho+=rho;w.individual+=individual;w.flow+=flow;
}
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
    Output(const fs::path& folder):individuals(folder/"individuals.csv"),frames(folder/"frames.csv"),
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
    Strategy sf,sa;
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
    const auto& w=walking.at(a.id);
    walking_csv<<a.id<<','<<w.distance<<','<<w.decisions<<','<<w.rho<<','<<w.individual<<','<<w.flow<<'\n';
    const auto& counts=transfer.at(a.id);
    speed_audit<<a.id<<','<<counts.frames<<','<<counts.low_adjusted<<','<<counts.low_command<<','
               <<counts.low_actual<<','<<counts.low_both<<'\n';
    out.individuals<<a.id<<','<<a.added<<','<<t<<','<<arrived<<','<<a.dist<<','<<a.slow<<','
                   <<a.support<<','<<direction(s,a.id)<<'\n';
}

void simulate(const Scene& scene,const std::string& scene_name,Variant config,Output& out,int limit) {
    walking.resize(scene.requests.size());
    transfer.resize(scene.requests.size());
    setup_planner(scene.world);
    const auto& world=scene.world;
    const bool corridor=scene_name.rfind("ut_",0)==0;
    std::vector<Agent> agents;
    size_t admitted=0,due=0;
    Totals totals;
    int final_tick=0;
    for(int tick=0;tick<std::min(scene.ticks,limit);++tick) {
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
            if(timed) totals.times[stage-1]+=std::chrono::duration<double,std::micro>(Clock::now()-before).count()/n;
        };
        if(timed) ++totals.timed_frames;
        auto record=[&](const Agent& a,const char* kind,const char* layer) {
            out.events<<t<<','<<a.id<<','<<a.p.x<<','<<a.p.y<<','<<kind<<','<<layer<<'\n';
        };
        auto alternate=[&](Agent& a,const Strategy& s,const char* layer) {
            if(t-a.last_plan+1e-9<config.cooldown*dt) return false;
            Route candidate=plan(world,a.p,a.goal,scene.guide,s);
            if(candidate.points.empty()) return false;
            // All named configurations set W to positive infinity.
            if(a.id==43){
                route_log<<t<<','<<agents.size()<<','<<layer<<','<<a.p.x<<','<<a.p.y;
                write_route_check(route_log,world,a.p,a.goal,scene.guide,s,candidate);
            }
            a.route=std::move(candidate);a.last_plan=t;
            record(a,"path_change",layer);
            return true;
        };
        measure(1,[&]{index_agents(agents);});
        measure(4,[&]{for(int i=0;i<n;++i) if(!agents[i].fixed) step[i].nearby=perceive(world,agents,i);});
        measure(5,[&]{for(int i=0;i<n;++i) {
            auto& a=agents[i];auto& z=step[i];
            if(a.fixed) continue;
            z.att=a.goal;
            if(!config.direct && !a.support) {
                bool valid=!a.route.points.empty();
                if(valid) z.att=attract(world,a.route,a.p);
                if((valid && a.route.att<=a.route.ref+1e-9) || (!valid && t-a.last_plan>=1-1e-9)) {
                    a.route=plan(world,a.p,a.goal,scene.guide,{});a.last_plan=t;
                    if(!a.route.points.empty()) {
                        record(a,"path_change","follow");z.att=attract(world,a.route,a.p);
                    } else ++totals.path_fail;
                }
                if(a.route.points.empty()) z.att=a.p;
            }
            z.pref=unit(z.att-a.p)*a.speed;
            z.tau=horizon(a,z.nearby,z.pref,z.att);
        }});
        measure(6,[&]{for(int i=0;i<n;++i) if(!agents[i].fixed && !agents[i].support && !config.direct)
            step[i].sf=velocity_strategy(world,agents,i,step[i].nearby,step[i].pref,step[i].tau,false);});
        measure(7,[&]{for(int i=0;i<n;++i) {
            auto& z=step[i];z.adj=config.flow && !agents[i].support?streams(agents,i,z.nearby,z.pref):z.pref;
        }});
        measure(8,[&]{for(int i=0;i<n;++i) {
            auto& a=agents[i];auto& z=step[i];
            if(a.fixed || a.support || config.direct) continue;
            z.sa=velocity_strategy(world,agents,i,z.nearby,z.adj,z.tau,true);
            if(config.check_a && !consistent(z.sa,z.sf) && !alternate(a,z.sa,"A") && config.strict) {
                z.adj=z.pref;z.sa=velocity_strategy(world,agents,i,z.nearby,z.adj,z.tau,true);
            }
        }});
        measure(9,[&]{for(int i=0;i<n;++i) if(!agents[i].fixed && norm2(step[i].adj)>1e-18)
            step[i].next=avoid(world,agents,i,step[i].nearby,step[i].adj,step[i].tau,nullptr).v;});
        measure(10,[&]{for(int i=0;i<n;++i) {
            auto& a=agents[i];auto& z=step[i];
            if(a.fixed || a.support || config.direct) continue;
            auto sc=velocity_strategy(world,agents,i,z.nearby,z.next,z.tau,true);
            if(config.check_c && !consistent(sc,z.sa) && !alternate(a,sc,"C") && config.strict) {
                auto constrained=avoid(world,agents,i,z.nearby,z.adj,z.tau,&z.sa);
                if(!constrained.found) ++totals.strict_empty;
                z.next=constrained.found?constrained.v:Vec{};
            }
        }});
        measure(11,[&]{for(int i=0;i<n;++i) if(!agents[i].fixed) step[i].force=contact(agents,i,step[i].nearby);});
        measure(12,[&]{
          std::vector<Vec> prediction(n);
          for(int i=0;i<n;++i)if(!agents[i].fixed){
            const auto& a=agents[i];const auto& z=step[i];
            prediction[i]=a.v+((z.next-a.v)/0.25+z.force/80.0)*dt;
          }
          const auto links=friction::collect(agents,step,dt);
          const auto audit=friction::solve(prediction,links);
          double vmax=0.;for(auto v:prediction)vmax=std::max(vmax,norm(v));
          damping_audit<<end<<','<<vmax<<','<<audit.contacts<<','<<audit.iterations<<','<<audit.residual<<','<<audit.before<<','<<audit.after<<'\n';
          if(vmax>8)throw std::runtime_error("8 m/s velocity guard");
          for(int i=0;i<n;++i) {
            auto& a=agents[i];auto& z=step[i];
            if(a.fixed) continue;
            a.v=prediction[i];
            Vec q=a.p+a.v*dt;
            if(std::any_of(z.nearby.edges.begin(),z.nearby.edges.end(),[&](const Edge& edge){return crosses(a.p,q,edge);})) {
                q=a.p;a.v={};++totals.wall_guard;
            }
            a.dir=unit(a.dir+(unit(z.next)-a.dir)*(dt/0.25));
            if(a.id==43){
                orbit_log<<t<<','<<agents.size()<<','<<a.p.x<<','<<a.p.y<<','<<a.goal.x<<','<<a.goal.y
                         <<','<<z.att.x<<','<<z.att.y<<','<<z.pref.x<<','<<z.pref.y<<','<<z.next.x<<','<<z.next.y
                         <<','<<a.v.x<<','<<a.v.y<<'\n';
            }
            auto& counts=transfer.at(a.id);
            ++counts.frames;
            counts.low_adjusted+=norm2(z.adj)<1.;
            counts.low_command+=norm2(z.next)<.25;
            counts.low_actual+=norm2(a.v)<.25;
            counts.low_both+=norm2(z.next)<.25 && norm2(a.v)<.25;
            double distance=norm(q-a.p);
            if(norm2(a.v)>=.25)walking.at(a.id).distance+=distance;
            if(!std::isfinite(distance)) throw std::runtime_error("Non-finite motion");
            totals.dist+=distance;a.dist+=distance;a.p=q;
            if(norm2(a.v)<0.25) a.slow+=dt;
        }});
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
        final_tick=tick+1;
        if(!corridor && ((admitted==scene.requests.size() && agents.empty()) || (scene_name=="demo" && demo_done))) break;
    }
    for(const auto& a:agents) log_agent(out,scene,a,final_tick*dt,false);
    for(int stage=1;stage<=12;++stage) {
        out.timing<<stage<<',';
        if(totals.timed_frames>0 && stage!=2 && stage!=3) out.timing<<totals.times[stage-1]/totals.timed_frames;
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
        speed_audit.exceptions(std::ios::badbit|std::ios::failbit);
        walking_csv.exceptions(std::ios::badbit|std::ios::failbit);
        walking_csv.open(folder/"walking.csv");
        orbit_log.open(folder/"orbit.csv");route_log.open(folder/"routes.csv");
        orbit_log<<std::setprecision(14)<<"t,n,x,y,gx,gy,ax,ay,px,py,nx,ny,vx,vy\n";
        route_log<<std::setprecision(14)<<"t,n,layer,x,y,clear,legal,compatible,same_class,chord,planned,ncuts,points\n";
        walking_csv<<std::setprecision(15)<<"id,moving_distance,decisions,rho_sum,individual_sum,flow_sum\n";
        speed_audit.open(folder/"transfer.csv");
        speed_audit<<"id,frames,adjusted_under_one,command_slow,actual_slow,both_slow\n";
        Output out(folder); damping_audit.open(folder/"damping.csv"); damping_audit<<std::setprecision(14)<<"t,max_speed,contacts,iterations,residual,energy_before,energy_after\n";
        simulate(scene,scene_file.stem().string(),variant(argv[2]),out,argc==5?std::stoi(argv[4]):scene.ticks);
    } catch(const std::exception& e) {std::cerr<<e.what()<<'\n';return 1;}
}
