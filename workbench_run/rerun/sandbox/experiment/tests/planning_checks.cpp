#include "../model.hpp"
#include <fstream>
#include <iomanip>
#include <iostream>
#include <stdexcept>

namespace {
std::vector<Vec> rectangle(double x0,double y0,double x1,double y1) {
    return {{x0,y0},{x1,y0},{x1,y1},{x0,y1}};
}
World room(std::vector<std::vector<Vec>> rings) {
    World w;w.rings=std::move(rings);
    std::reverse(w.rings.front().begin(),w.rings.front().end());
    for (int i=0;i<int(w.rings.size());++i) {
        const auto& r=w.rings[i];
        for (size_t j=0;j<r.size();++j) w.edges.push_back({r[j],r[(j+1)%r.size()],i});
    }
    return w;
}
void check(bool ok,const char* msg) {if (!ok) throw std::runtime_error(msg);}
double distance(Vec p,Vec a,Vec b) {
    Vec v=b-a;double t=std::clamp(dot(p-a,v)/std::max(1e-20,norm2(v)),0.,1.);
    return norm(p-a-v*t);
}
double clearance(const World& w,const Route& r) {
    double min_dist=1e20;
    for (size_t j=1;j<r.points.size();++j) {
        Vec a=r.points[j-1],b=r.points[j];
        for (const Edge& e:w.edges) {
            if (cross(b-a,e.a-a)*cross(b-a,e.b-a)<0 &&
                cross(e.b-e.a,a-e.a)*cross(e.b-e.a,b-e.a)<0) return 0;
            min_dist=std::min({min_dist,distance(a,e.a,e.b),distance(b,e.a,e.b),
                               distance(e.a,a,b),distance(e.b,a,b)});
        }
    }
    return min_dist;
}
double cross_y(const Route& r,double x) {
    for (size_t j=1;j<r.points.size();++j) {
        Vec a=r.points[j-1],b=r.points[j];
        if ((a.x<x)!=(b.x<x)) return a.y+(b.y-a.y)*(x-a.x)/(b.x-a.x);
    }
    throw std::runtime_error("route did not cross test abscissa");
}
void scenario(const char* path) {
    std::ifstream in(path);
    in.exceptions(std::ios::failbit|std::ios::badbit);
    int ticks,n,ng,nr;
    in>>ticks>>n>>ng>>nr;
    World w;
    for (int i=0;i<n;++i) {
        int k;in>>k;std::vector<Vec> ring(k);
        for (Vec& v:ring) in>>v.x>>v.y;
        for (int j=0;j<k;++j) w.edges.push_back({ring[j],ring[(j+1)%k],i});
        w.rings.push_back(std::move(ring));
    }
    Strategy guide(n);
    for (int j=0;j<ng;++j) {int i;in>>i;guide.at(i)=-1;}
    setup_planner(w);
    double min_dist=1e20;
    int tested=0,failed=0;
    for (int i=0;i<nr;++i) {
        int tick,fixed,support,alts;double speed;Vec p,g;
        in>>tick>>p.x>>p.y>>g.x>>g.y>>speed>>fixed>>support>>alts;
        for (int j=0;j<alts;++j) {Vec skip;in>>skip.x>>skip.y;}
        if (fixed || support) continue;
        Route r=plan(w,p,g,guide,{});
        ++tested;
        if (r.points.empty()) ++failed;
        else min_dist=std::min(min_dist,clearance(w,r));
    }
    std::cout<<path<<" requested="<<tested<<" unreachable="<<failed<<" minimum_clearance="<<min_dist<<"\n";
    check(failed==0 && min_dist>=.499994,"registered scene start-to-goal check");
}
}
int main(int argc,char** argv) {
    World w=room({rectangle(0,0,14,10),rectangle(5,3,9,7)});
    setup_planner(w);
    for (int direction:{-1,1}) for (int side:{-1,1}) {
        Vec p{direction==1?1.:13.,5},g{14.-p.x,5};
        Strategy guide{0,static_cast<signed char>(side)};
        Route r=plan(w,p,g,guide,{});
        check(r.points.size()>2,"missing detour");
        check(r.strategy.size()==2 && r.strategy[1]==side,"wrong obstacle label");
        double y=cross_y(r,7),d=clearance(w,r);
        check(direction*side*(y-5)>2,"took wrong physical side");
        check(d>=.499994,"clearance along detour");
        std::cout<<"detour direction="<<direction<<" decision="<<side<<" y="<<y<<" clearance="<<d<<"\n";
        Route conflict=plan(w,p,g,guide,{0,static_cast<signed char>(-side)});
        check(conflict.points.empty(),"contradictory requirements unexpectedly crossed obstacle cuts");
    }
    check(plan(w,{6,4},{13,5},{},{}).points.empty(),"start inside obstacle");
    Route restore=plan(w,{.30,1.8},{3,1.8},{},{});
    check(!restore.points.empty() && std::abs(clearance(w,restore)-.30)<1e-6,"endpoint recovery");

    for (double gap:{.95,1.,1.05}) {
        World c=room({rectangle(0,0,10,10),rectangle(4,gap,6,10-gap)});
        setup_planner(c);Route r=plan(c,{2,5},{8,5},{},{});
        check(r.points.empty()==(gap<1),"gap reachability");
        if (!r.points.empty()) check(clearance(c,r)>=.499994,"gap clearance");
        std::cout<<"gap="<<gap<<" reachable="<<!r.points.empty()<<"\n";
    }
    World empty=room({rectangle(0,0,20,10)});setup_planner(empty);
    Route r=plan(empty,{1,1},{18,1},{},{});
    Vec a=attract(empty,r,{1,1});
    check(norm(a-Vec{6,1})<1e-7 && std::abs(route_suffix(r)-12)<1e-7,"initial attraction");
    a=attract(empty,r,{3.2,2});
    check(norm(a-Vec{8.2,1})<1e-7 && std::abs(r.ref-2.2)<1e-7,"reference projection");
    a=attract(empty,r,{2,1});
    check(std::abs(r.ref-2.2)<1e-7,"backward reference");
    std::cout<<"lookahead="<<r.att-r.ref<<" ref="<<r.ref<<" suffix="<<route_suffix(r)<<"\n";

    World shadow=room({rectangle(0,0,10,10),rectangle(4.9,4,5.1,5)});setup_planner(shadow);
    Route occluded;occluded.points={{1,8},{9,8}};
    a=attract(shadow,occluded,{5,1});
    check(std::abs(a.x-(5.-.1*7./3.))<1e-7 && a.y==8,"first occluder along segment");
    std::cout<<"first_visibility_boundary_x="<<std::setprecision(10)<<a.x<<"\n";
    for (int i=1;i<argc;++i) scenario(argv[i]);
}
