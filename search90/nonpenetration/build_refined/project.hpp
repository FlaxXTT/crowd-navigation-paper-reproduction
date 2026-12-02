#pragma once
#include "model.hpp"
#include <numeric>
#include <stdexcept>

namespace hard {
constexpr double radius=.25,diameter=.50,reach=.8,tolerance=1e-7;
struct Constraint {int i,j; Vec n,anchor; double minimum;};
struct Audit {double speed=0,pair_depth=0,wall_depth=0;int corrections=0,sweeps=0,wall_cross=0;};
inline Vec nearest(Vec p,Vec a,Vec b) {
    Vec d=b-a;return a+d*std::clamp(dot(p-a,d)/std::max(norm2(d),1e-30),0.,1.);
}
inline bool intersect(Vec a,Vec b,Vec c,Vec d){
    Vec u=b-a,v=d-c;double det=cross(u,v);
    if(std::abs(det)<1e-12)return false;
    double t=cross(c-a,v)/det,s=cross(c-a,u)/det;
    return t>=0&&t<=1&&s>=0&&s<=1;
}
inline double sweep_wall(Vec p,Vec q,const Edge& e) {
    if(intersect(p,q,e.a,e.b))return 0;
    return std::sqrt(std::min({norm2(p-nearest(p,e.a,e.b)),norm2(q-nearest(q,e.a,e.b)),
        norm2(e.a-nearest(e.a,p,q)),norm2(e.b-nearest(e.b,p,q))}));
}

inline Audit project(const std::vector<Agent>& agents,const World& world,std::vector<Vec>& q,bool enabled) {
    std::vector<Constraint> constraints;
    std::vector<int> order(agents.size());std::iota(order.begin(),order.end(),0);
    std::sort(order.begin(),order.end(),[&](int i,int j){return agents[i].p.x==agents[j].p.x?i<j:agents[i].p.x<agents[j].p.x;});
    const double pair_range=diameter+2*reach;
    for(size_t k=0;k<order.size();++k){
        int i=order[k];Vec p=agents[i].p;
        for(size_t l=k+1;l<order.size();++l){
            int j=order[l];Vec d=p-agents[j].p;
            if(-d.x>pair_range)break;
            if(norm2(d)>pair_range*pair_range || (agents[i].fixed&&agents[j].fixed))continue;
            Vec n=norm2(d)>1e-20?unit(d):Vec{i<j?-1.:1.,0};
            constraints.push_back({i,j,n,{},diameter});
        }
        if(agents[i].fixed)continue;
        for(size_t j=0;j<world.edges.size();++j){
            const auto& e=world.edges[j];Vec a=nearest(p,e.a,e.b),d=p-a;
            if(norm2(d)>(radius+reach)*(radius+reach))continue;
            Vec n=norm2(d)>1e-20?unit(d):unit(Vec{e.b.y-e.a.y,e.a.x-e.b.x});
            constraints.push_back({i,-1-int(j),n,a,radius});
        }
    }
    // Request order is the deterministic tie-breaker for the projected constraints.
    std::sort(constraints.begin(),constraints.end(),[](const auto& a,const auto& b){
        return a.i==b.i?a.j<b.j:a.i<b.i;
    });
    Audit out;
    if(enabled)for(int iteration=0;iteration<4096;++iteration){
        double deepest=0;
        for(const auto& c:constraints){
            int i=c.i,j=c.j;Vec base=j<0?c.anchor:q[j];
            double depth=c.minimum-dot(q[i]-base,c.n);
            if(depth<=tolerance)continue;
            deepest=std::max(depth,deepest);
            double w=j<0||agents[j].fixed?1.:agents[i].fixed?0.:.5;
            q[i]=q[i]+c.n*(depth*w);
            if(j>=0)q[j]=q[j]-c.n*(depth*(1.-w));
            ++out.corrections;
        }
        out.sweeps=iteration+1;
        if(deepest<=tolerance)break;
    }
    for(size_t i=0;i<q.size();++i)out.speed=std::max(out.speed,norm(q[i]-agents[i].p)/.1);
    for(const auto& c:constraints){
        int i=c.i,j=c.j;
        if(j>=0){
            Vec r0=agents[i].p-agents[j].p,r1=q[i]-q[j];
            out.pair_depth=std::max(out.pair_depth,diameter-norm(nearest({},r0,r1)));
        }else{
            const auto&e=world.edges[-1-j];
            if(intersect(agents[i].p,q[i],e.a,e.b))++out.wall_cross;
            out.wall_depth=std::max(out.wall_depth,radius-sweep_wall(agents[i].p,q[i],e));
        }
    }
    return out;
}
}
