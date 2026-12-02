#ifdef JOINT_ENDPOINTS
#include "../planner_variant/planning.cpp"
#else
#include "../../experiment/planning.cpp"
#endif
#include <iomanip>
#include <iostream>
#include <random>
#include <stdexcept>

namespace {
void require(bool test, const char* message) {
    if (!test) throw std::runtime_error(message);
}

std::vector<Vec> box(double x0, double y0, double x1, double y1) {
    return {{x0,y0},{x1,y0},{x1,y1},{x0,y1}};
}

World make_world(std::vector<std::vector<Vec>> rings) {
    World w;
    w.rings=std::move(rings);
    std::reverse(w.rings.front().begin(),w.rings.front().end());
    for (int i=0;i<int(w.rings.size());++i) {
        const auto& r=w.rings[i];
        for (size_t j=0;j<r.size();++j) w.edges.push_back({r[j],r[(j+1)%r.size()],i});
    }
    return w;
}

double length(const std::vector<Vec>& points) {
    double sum=0.;
    for (size_t i=1;i<points.size();++i) sum+=norm(points[i]-points[i-1]);
    return sum;
}

// Independent graph solver. Reuse the frozen geometric predicates so that
// endpoint selection and graph search are the only varying factors.
std::vector<std::pair<int,double>> candidates(Entry e,bool goal,const Strategy& guide,const Strategy& target) {
    std::vector<std::pair<double,int>> ordered;
    for (int i=0;i<int(m.axis.size());++i) {
        const Node& n=m.axis[i];
        if (n.cell>=0 && !n.arcs.empty()) ordered.emplace_back(norm2(n.p-e.p),i);
    }
    std::sort(ordered.begin(),ordered.end());
    if (ordered.size()>24) ordered.resize(24);
    std::vector<std::pair<int,double>> valid;
    for (auto [squared,i]:ordered) {
        const Node& n=m.axis[i];
        if (trace(e.p,e.cell,n.p,n.cell).empty()) continue;
        auto word=goal?crossings(n.p,e.p):crossings(e.p,n.p);
        if (allowed(word,guide,target)) valid.emplace_back(i,std::sqrt(squared));
    }
    return valid;
}

double dijkstra(Entry a,Entry b,const Strategy& guide,const Strategy& target) {
    using Item=std::pair<double,int>;
    std::priority_queue<Item,std::vector<Item>,std::greater<Item>> queue;
    std::vector<double> cost(m.axis.size(),infinity);
    for (auto [node,distance]:candidates(a,false,guide,target)) {
        cost[node]=distance;
        queue.emplace(distance,node);
    }
    while (!queue.empty()) {
        auto [current,node]=queue.top();
        queue.pop();
        if (current!=cost[node]) continue;
        for (const Arc& arc:m.axis[node].arcs) {
            double alternative=current+arc.length;
            if (alternative<cost[arc.to] && allowed(arc.cuts,guide,target)) {
                cost[arc.to]=alternative;
                queue.emplace(alternative,arc.to);
            }
        }
    }
    double best=infinity;
    for (auto [node,distance]:candidates(b,true,guide,target)) best=std::min(best,cost[node]+distance);
    return best;
}

void endpoints() {
    World w=make_world({box(0,0,16,12),box(3,2,4,9),box(7,1,8,7),box(10,4,11,10)});
    setup_planner(w);
    Vec p{6,.5},q{8.5,.5};
    for (bool reverse:{false,true}) {
        Vec start=reverse?q:p,goal=reverse?p:q;
        int accept=reverse?1:-1;
        for (bool use_target:{false,true}) {
            Strategy requirement{0,0,(signed char)accept,(signed char)accept};
            Strategy guide=use_target?Strategy{}:requirement;
            Strategy target=use_target?requirement:Strategy{};
            Entry a=enter(w,start),b=enter(w,goal);
            auto word=crossings(start,goal);
            require(word.size()==1 && allowed(word,guide,target),"expected a permitted crossing");
            require(std::abs(dijkstra(a,b,guide,target)-2.5)<1e-8,"graph witness cost");
            auto route=plan(w,start,goal,guide,target);
            std::cout<<"endpoint reverse="<<reverse<<" target="<<use_target
                     <<" points="<<route.points.size()<<" length="<<length(route.points)<<" graph_optimum=2.5\n";
#ifdef JOINT_ENDPOINTS
            require(route.points.size()==2 && std::abs(length(route.points)-2.5)<1e-9,"lost legal straight path");
            require(path_cuts(route.points)==word && allowed(word,guide,target),"route crossing");
#else
            require(route.points.empty(),"frozen counterexample changed");
#endif
            Strategy opposite{0,0,(signed char)-accept,0};
            require(!allowed(word,opposite,{}),"directional negative control");
            auto other=plan(w,start,goal,opposite,{});
            require(other.points.empty() || (path_cuts(other.points)!=word && allowed(path_cuts(other.points),opposite,{})),
                    "forbidden straight path returned");
        }
    }

    // An empty room admits the Euclidean path in one convex cell.
    World plain=make_world({box(0,0,16,12)});
    setup_planner(plain);
    Route straight=plan(plain,{1,1},{12,8},{},{});
    require(straight.points.size()==2 && std::abs(length(straight.points)-std::sqrt(170.))<1e-9,
            "convex direct path");
    Route stationary=plan(plain,{4,4},{4,4},{},{});
    require(stationary.points.size()==1,"coincident endpoints");
    Entry same_entry=enter(plain,{4,4});
    Corridor same_axis=search(same_entry,same_entry,{},{},false);
    require(!same_axis.cells.empty() && std::abs(length(same_axis.spine)-dijkstra(same_entry,same_entry,{},{}))<1e-8,
            "shared terminal node");
}

void analytic_funnel() {
    // A strip of four convex cells separated by three vertical portals.
    // Linear interpolation of the portal bounds defines their other walls.
    for (bool grazing:{false,true}) {
        m=Planner{};
        m.cells.resize(4);
        for (int i=0;i<3;++i) {
            double x=i+1;
            double bottom=grazing?0.:(i==1?-2.:1.);
            Portal forward{{x,bottom+1.},{x,bottom}};
            m.cells[i].neighbors.push_back(i+1);
            m.cells[i].doors.push_back(forward);
            m.cells[i+1].neighbors.push_back(i);
            m.cells[i+1].doors.push_back({forward.right,forward.left});
        }
        for (bool reverse:{false,true}) {
            Corridor corridor;
            corridor.cells=reverse?std::vector<int>{3,2,1,0}:std::vector<int>{0,1,2,3};
            Vec p{reverse?4.:0.,0.},q{4.-p.x,0.};
            auto route=funnel(corridor,p,q);
            double expected=grazing?4.:2.*std::sqrt(2.)+2.*std::sqrt(5.);
            require(std::abs(length(route)-expected)<1e-8,"analytic funnel length");
            if (!grazing) {
                require(route.size()==5,"analytic funnel corners");
                for (int j=1;j<=3;j++) {
                    require(norm(route[j]-Vec{double(reverse?4-j:j),j==2?-1.:1.})<1e-8,
                            "analytic funnel corner coordinates");
                }
            }
        }
    }
    std::cout<<"analytic_funnel zigzag_and_grazing_both_directions=4\n";
}

void rotations() {
    for (double gap:{.99,1.,1.002,1.005}) {
        for (double degrees:{0.,5.625,11.25}) {
            const double angle=degrees*pi/180.;
            auto rotate=[&](Vec p){return Vec{p.x*std::cos(angle)-p.y*std::sin(angle),
                                                 p.x*std::sin(angle)+p.y*std::cos(angle)};};
            auto outer=box(0,0,10,10),inner=box(4,gap,6,10-gap);
            for (auto* ring:{&outer,&inner}) for (Vec& v:*ring) v=rotate(v);
            World w=make_world({outer,inner});
            setup_planner(w);
            auto route=plan(w,rotate({2,5}),rotate({8,5}),{},{});
            bool reachable=!route.points.empty();
            std::cout<<"rotation gap="<<gap<<" angle="<<degrees<<" reachable="<<reachable<<"\n";
            bool polygon_result=gap>=1. && (degrees!=5.625 || gap>=1.005);
            require(reachable==polygon_result,"clearance rotation control changed");
        }
    }
}

void oracle_sweep() {
    World w=make_world({box(0,0,16,12),box(3,2,4,9),box(7,1,8,7),box(10,4,11,10)});
    setup_planner(w);
    std::vector<Vec> pts;
    for (int x=1;x<=31;++x) for (int y=1;y<=23;++y) {
        Vec p{x*.5,y*.5};
        if (locate(p)>=0) pts.push_back(p);
    }
    std::mt19937 rng(121);
    int reachable=0,availability_disagreements=0,cost_disagreements=0,funnel_controls=0;
    for (int k=0;k<4000;++k) {
        Vec p=pts[rng()%pts.size()],q=pts[rng()%pts.size()];
        Strategy guide(4),target(4);
        for (int i=1;i<4;++i) {guide[i]=int(rng()%3)-1;target[i]=int(rng()%3)-1;}
        Entry a=enter(w,p),b=enter(w,q);
        Corridor c=search(a,b,guide,target,false);
        double best=dijkstra(a,b,guide,target);
        reachable+=std::isfinite(best);
        if (std::isfinite(best)!=!c.cells.empty()) ++availability_disagreements;
        if (!c.cells.empty() && std::abs(length(c.spine)-best)>1e-7) ++cost_disagreements;
        if (c.cells.empty()) continue;
        auto shortened=funnel(c,p,q);
        if (shortened.empty() || path_cuts(shortened)!=c.cuts) continue;
        require(length(shortened)<=length(c.spine)+1e-7,"funnel length exceeds spine");
        for (size_t j=1;j<shortened.size();++j) {
            require(!trace(shortened[j-1],locate(shortened[j-1]),shortened[j],locate(shortened[j])).empty(),
                    "funnel left the clearance mesh");
        }
        ++funnel_controls;
    }
    std::cout<<"sweep n=4000 reachable="<<reachable<<" availability_disagreements="<<availability_disagreements
             <<" cost_disagreements="<<cost_disagreements<<" funnel_controls="<<funnel_controls<<"\n";
#ifdef JOINT_ENDPOINTS
    require(availability_disagreements==0 && cost_disagreements==0,"joint A* disagrees with Dijkstra");
#endif
}
}
int main() {
    std::cout<<std::setprecision(12);
    endpoints();
    analytic_funnel();
    rotations();
    oracle_sweep();
}
