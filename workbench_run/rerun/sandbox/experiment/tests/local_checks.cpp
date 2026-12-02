#include "../model.hpp"
#include <chrono>
#include <iostream>
#include <random>
#include <stdexcept>
#include <string>

namespace {
void check(bool ok,const char* label){
    if(!ok)throw std::runtime_error(label);
    std::cout<<"PASS "<<label<<"\n";
}
bool close(double a,double b){return std::abs(a-b)<1e-7;}
Agent agent(Vec p,Vec v={}){
    Agent a;a.p=p;a.v=v;a.dir={1,0};a.goal={15,0};a.speed=1.2;return a;
}
World world(std::vector<Edge> edges,int objects){
    World w;w.rings.resize(objects);w.edges=std::move(edges);return w;
}
void visibility(){
    World w=world({{{1,.5},{1,-.5},0},{{2,2},{2,-2},1}},2);
    std::vector<Agent> agents{agent({0,0}),agent({3,0}),agent({1,2}),agent({-.1,0}),agent({-1,0})};
    index_agents(agents);auto n=perceive(w,agents,0);
    std::vector<std::pair<double,double>> runs;
    for(auto e:n.edges)if(e.obj==1)runs.push_back({e.b.y,e.a.y});
    std::sort(runs.begin(),runs.end());
    check(runs.size()==2 && close(runs[0].first,-2) && close(runs[0].second,-1)
        && close(runs[1].first,1) && close(runs[1].second,2),"exact partial edge occlusion");
    check(n.agents==std::vector<int>{2,3},"wall and FOV occlusion plus rear contact");
    World circle=world({{{4,5},{4,-5},0}},1);
    index_agents(agents);n=perceive(circle,agents,0);
    check(n.edges.size()==1 && close(n.edges[0].a.y,3) && close(n.edges[0].b.y,-3),"metric clipping at 5 m");
    World empty;
    agents={agent({0,0})};
    for(int j=1;j<=15;++j)agents.push_back(agent({double(j),0}));
    agents.push_back(agent({-.3,0}));index_agents(agents);n=perceive(empty,agents,0);
    check(n.agents==std::vector<int>{1,2,3,4,5,6,7,8,9,10,16},"ten closest with unlimited range plus rear overlap");
    World distant=world({{{8,1},{8,-1},0}},1);
    n=perceive(distant,agents,0);
    check(n.edges.empty() && close(horizon(agents[0],n,{1.2,0},{12,0}),7.75/1.2),"full-scene static TTC beyond nearby walls");
    World cap=world({{{2,2},{2,.2},0}},1);
    n=perceive(cap,agents,0);
    check(close(horizon(agents[0],n,{1.2,0},{5,0}),1.85/1.2),"swept disk strikes segment endpoint");
}
void strategies(){
    World w=world({},1);
    std::vector<Agent> a={agent({0,0}),agent({1,.5}),agent({1,-.5}),agent({.7,1},{0,-1}),agent({1,1},{0,-1}),
                          agent({-1,1}),agent({4,1}),agent({1,-1},{0,2})};
    Nearby n;n.agents={1,2,3,4,5,6,7};
    auto s=velocity_strategy(w,a,0,n,{1,0},2,true);
    check(s==Strategy{0,0,-1,1,-1,0,0,0,-1},"agent strips, simultaneous crossing, earlier/later arrival");
    n.edges={{{-1,1},{4,1},0}};
    check(velocity_strategy(w,a,0,n,{1,0},1,false)==Strategy{-1},"edge-parallel R");
    check(velocity_strategy(w,a,0,n,{-1,0},1,false)==Strategy{1},"edge-parallel L");
    check(velocity_strategy(w,a,0,n,{0,1},2,false)==Strategy{0},"perpendicular edge undecided");
    n.edges={{{1,1},{2,1},0}};
    check(velocity_strategy(w,a,0,n,{0,1},2,false)==Strategy{1},"cross extension near first endpoint");
    n.edges={{{-1,1},{4,1},0},{{4,-1},{-1,-1},0},{{-1,2},{4,2},0}};
    check(velocity_strategy(w,a,0,n,{1,0},1,false)==Strategy{0},"per-object conflict remains X on third vote");
    check(velocity_strategy(w,a,0,n,{},3,true)==Strategy(9,0),"zero velocity");
    check(velocity_strategy(w,a,0,n,{1,0},0,true)==Strategy(9,0),"zero time window");
}
void sampling(){
    World w=world({},2);std::vector<Agent> a={agent({0,0},{1,0})};Nearby n;
    auto open=avoid(w,a,0,n,{1.2,0},3,nullptr);
    check(open.found && close(open.v.x,.6) && close(open.v.y,0) && open.s.empty(),"signed speed term chooses half speed in open space");
    a.push_back(agent({1,0},{1,0}));n.agents={1};
    auto moving=avoid(w,a,0,n,{1.2,0},3,nullptr);
    a[1].v={};auto stopped=avoid(w,a,0,n,{1.2,0},3,nullptr);
    check(close(moving.v.x,.6) && close(moving.v.y,0) && std::abs(stopped.v.y)>.01,"dynamic collision prediction distinguishes moving/stopped neighbor");
    n.agents.clear();n.edges={{{-13,-7},{7,13},0},{{-7,13},{13,-7},1}};
    Strategy target{1,1};
    auto fallback=avoid(w,a,0,n,{1.2,0},3,&target);
    check(!fallback.found && norm2(fallback.v)==0 && fallback.s==Strategy(4,0),"Strict empty sample set reported and stopped");
    target={1,0};auto constrained=avoid(w,a,0,n,{1.2,0},3,&target);
    check(constrained.found && consistent(velocity_strategy(w,a,0,n,constrained.v,3,true),target)
        && constrained.s==velocity_strategy(w,a,0,n,constrained.v,3,true),"Strict enforces requested signs");
}
// Independent time-of-contact oracle: squared distance to a point or line
// segment is convex along linear motion. Minimize it on the finite interval,
// then bisect the first threshold crossing from the left.
template<class F> double reference_range(F squared_separation,double radius,double speed){
    const double end=5/speed,r2=radius*radius;
    if(squared_separation(0)<=r2)return 0;
    double lo=0,hi=end;
    for(int k=0;k<65;++k){
        const double a=(2*lo+hi)/3,b=(lo+2*hi)/3;
        if(squared_separation(a)<squared_separation(b))hi=b;else lo=a;
    }
    hi=(lo+hi)/2;
    if(squared_separation(hi)>r2)return 5;
    lo=0;
    for(int k=0;k<55;++k){
        const double t=(lo+hi)/2;
        if(squared_separation(t)>r2)lo=t;else hi=t;
    }
    return speed*hi;
}
double reference_score(Vec v,const std::vector<Agent>& agents,const Nearby& n,Vec adj){
    const auto& me=agents[0];const double speed=norm(v);
    double distance=5;
    for(int j:n.agents){
        const auto& b=agents[j];
        auto separation=[&](double t){return norm2((b.p+b.v*t)-(me.p+v*t));};
        distance=std::min(distance,reference_range(separation,.5,speed));
    }
    for(const Edge& e:n.edges){
        Vec edge=e.b-e.a;
        auto separation=[&](double t){
            Vec q=me.p+v*t-e.a;
            return norm2(q-edge*std::clamp(dot(q,edge)/norm2(edge),0.0,1.0));
        };
        distance=std::min(distance,reference_range(separation,.25,speed));
    }
    auto angle=[](Vec x,Vec y){return std::abs(std::atan2(cross(x,y),dot(x,y)));};
    return 5-distance+angle(v,adj)+angle(v,me.v)+(speed-me.speed)/me.speed;
}
void exhaustive_comparison(){
    constexpr double pi=3.14159265358979323846;
    std::mt19937 rng(12345);std::uniform_real_distribution<double> draw(-1,1);
    World w=world({},3);
    bool matched=true,matched_strict=true;
    for(int rep=0;rep<80;++rep){
        Vec adjusted={1,draw(rng)*.6};
        std::vector<Agent> a{agent({0,0},{1,draw(rng)})};Nearby n;
        for(int k=0;k<6;++k){
            a.push_back(agent({2+1.8*draw(rng),1.7*draw(rng)},{draw(rng),draw(rng)}));
            n.agents.push_back(k+1);
        }
        for(int k=0;k<3;++k){
            Vec p={2+draw(rng),2*draw(rng)},d={.2+.1*draw(rng),.6+.5*draw(rng)};
            n.edges.push_back({p+d,p-d,k});
        }
        Strategy target(w.rings.size()+a.size());
        for(auto& value:target)value=static_cast<signed char>(draw(rng)>.5?1:(draw(rng)<-.5?-1:0));
        double best=1e30,strict_best=1e30;
        for(int k=-7;k<=7;++k)for(double fraction:{.5,1.0}){
            const double angle=std::atan2(adjusted.y,adjusted.x)+k*pi/14;
            const Vec candidate=Vec{std::cos(angle),std::sin(angle)}*(a[0].speed*fraction);
            double score=reference_score(candidate,a,n,adjusted);
            best=std::min(best,score);
            if(consistent(velocity_strategy(w,a,0,n,candidate,2.5,true),target))strict_best=std::min(strict_best,score);
        }
        auto answer=avoid(w,a,0,n,adjusted,2.5,nullptr),strict=avoid(w,a,0,n,adjusted,2.5,&target);
        matched &= answer.found && std::abs(reference_score(answer.v,a,n,adjusted)-best)<1e-6;
        matched_strict &= strict_best>1e20?!strict.found:(strict.found && std::abs(reference_score(strict.v,a,n,adjusted)-strict_best)<1e-6);
    }
    check(matched,"80 scenes vs exhaustive all-30 numerical contact oracle");
    check(matched_strict,"80 constrained scenes vs exhaustive all-30 numerical contact oracle");
}
void streams_and_contact(){
    World w;std::vector<Agent> a={agent({0,0},{1,0}),agent({1,0},{.6,0})};index_agents(a);
    auto n=perceive(w,a,0);
    const double l=std::pow(1-6*.25*.25/64,3);
    auto s=streams(a,0,n,{1.2,0});
    check(close(s.x,.6*(1-l)+1.2*l) && close(s.y,0),"Streams density and speed interpolation");
    a[1].v={-1,0};
    check(close(streams(a,0,n,{1.2,0}).x,1.2),"Streams excludes opposite velocity");
    // The sixth and later people count towards density even when all share
    // the same stream speed. This example also exceeds the ten-neighbor cap.
    for(int j=2;j<=12;++j)a.push_back(agent({1+.1*j,0},{.6,0}));
    a[1].v={.6,0};index_agents(a);n=perceive(w,a,0);
    const double dense_l=std::pow(1-12*6*.25*.25/64,3);
    check(close(streams(a,0,n,{1.2,0}).x,.6*(1-dense_l)+1.2*dense_l),"Streams density uses all visible agents inside 8 m");
    a={agent({0,0}),agent({.4,0})};index_agents(a);
    auto na=perceive(w,a,0),nb=perceive(w,a,1);
    Vec fa=contact(a,0,na),fb=contact(a,1,nb);
    check(close(fa.x,-200) && close(fb.x,200) && close(norm(fa+fb),0),"agent contact force equal and opposite");
    n={};n.edges={{{-1,.15},{1,.15},0}};
    check(close(contact(a,0,n).y,-200),"wall pushes toward free space");
}
void benchmark(){
    // Fixed snapshot, isolated from the paper's scenes and outputs.
    World w;
    for(int row=0;row<3;++row)for(int col=0;col<4;++col){
        Vec c={6.*col,6.*row};
        std::vector<Vec> ring{c+Vec{-.5,-.5},c+Vec{.5,-.5},c+Vec{.5,.5},c+Vec{-.5,.5}};
        int obj=int(w.rings.size());w.rings.push_back(ring);
        for(int k=0;k<4;++k)w.edges.push_back({ring[k],ring[(k+1)%4],obj});
    }
    std::vector<Agent> agents;
    for(int row=0;row<16;++row)for(int col=0;col<24;++col){
        Vec p={col*.82-1,row*.8-1};bool inside=false;
        for(auto& ring:w.rings)if(p.x>=ring[0].x-.25 && p.x<=ring[2].x+.25 && p.y>=ring[0].y-.25 && p.y<=ring[2].y+.25)inside=true;
        if(inside)continue;
        auto a=agent(p,{.8,(row%3-1)*.2});agents.push_back(a);
    }
    constexpr int frames=80;double checksum=0;
    auto start=std::chrono::steady_clock::now();
    for(int f=0;f<frames;++f){
        index_agents(agents);
        for(size_t i=0;i<agents.size();++i){
            const auto& a=agents[i];auto n=perceive(w,agents,int(i));Vec preferred={1.2,0};
            double tau=horizon(a,n,preferred,a.p+Vec{5,0});
            auto sf=velocity_strategy(w,agents,int(i),n,preferred,tau,false);
            Vec adjusted=streams(agents,int(i),n,preferred);
            auto sa=velocity_strategy(w,agents,int(i),n,adjusted,tau,true);
            auto c=avoid(w,agents,int(i),n,adjusted,tau,nullptr);
            auto sc=velocity_strategy(w,agents,int(i),n,c.v,tau,true);
            if(!consistent(sc,sa))c=avoid(w,agents,int(i),n,adjusted,tau,&sa);
            checksum+=norm(c.v)+sf.size()+contact(agents,int(i),n).x;
        }
    }
    const double wall_time=std::chrono::duration<double>(std::chrono::steady_clock::now()-start).count();
    std::cout<<"BENCH steps="<<frames*agents.size()<<" seconds="<<wall_time
             <<" us_per_agent_frame="<<wall_time*1e6/(frames*agents.size())<<" checksum="<<checksum<<"\n";
}
}
int main(int argc,char** argv){
    if(argc==2 && std::string(argv[1])=="--bench"){benchmark();return 0;}
    try{visibility();strategies();sampling();streams_and_contact();exhaustive_comparison();}
    catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<"\n";return 1;}
    return 0;
}
