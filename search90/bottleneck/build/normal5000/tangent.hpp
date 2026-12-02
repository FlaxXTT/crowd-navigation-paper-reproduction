#pragma once
#include "model.hpp"
#include <stdexcept>

namespace friction {
struct Link {int i,j;Vec tangent;double a;};
struct Audit {int contacts=0,iterations=0;double before=0,after=0,residual=0;};
inline double inner(const std::vector<Vec>& x,const std::vector<Vec>& y){
    double s=0;for(size_t i=0;i<x.size();++i)s+=dot(x[i],y[i]);return s;
}
inline void apply(const std::vector<Vec>& x,const std::vector<Link>& links,std::vector<Vec>& y){
    y=x;
    for(const auto& c:links){
        Vec relative=x[c.i]-(c.j>=0?x[c.j]:Vec{});
        Vec impulse=c.tangent*(c.a*dot(relative,c.tangent));
        y[c.i]=y[c.i]+impulse;
        if(c.j>=0)y[c.j]=y[c.j]-impulse;
    }
}
inline Audit solve(std::vector<Vec>& x,const std::vector<Link>& links){
    Audit out;out.contacts=int(links.size());out.before=40*inner(x,x);out.after=out.before;
    if(links.empty())return out;
    const auto rhs=x;std::vector<Vec> Ax,r(x.size()),p,Ap;
    apply(x,links,Ax);
    for(size_t i=0;i<x.size();++i)r[i]=rhs[i]-Ax[i];
    p=r;double rr=inner(r,r);const double limit=1e-11*std::max(1.,std::sqrt(inner(rhs,rhs)));
    for(size_t k=0;k<4*x.size()+16 && rr>limit*limit;++k){
        apply(p,links,Ap);
        const double denom=inner(p,Ap);
        if(!(denom>0))throw std::runtime_error("invalid damping system");
        double alpha=rr/denom;
        for(size_t i=0;i<x.size();++i){x[i]=x[i]+p[i]*alpha;r[i]=r[i]-Ap[i]*alpha;}
        double next=inner(r,r),beta=next/rr;
        for(size_t i=0;i<x.size();++i)p[i]=r[i]+p[i]*beta;
        rr=next;++out.iterations;
    }
    apply(x,links,Ax);
    for(size_t i=0;i<x.size();++i)r[i]=rhs[i]-Ax[i];
    out.after=40*inner(x,x);out.residual=std::sqrt(inner(r,r));
    if(!std::isfinite(out.after)||out.after>out.before+1e-9*std::max(1.,out.before)||out.residual>1.1*limit)
        throw std::runtime_error("implicit damping verification failed");
    return out;
}
template<class Step>
std::vector<Link> collect(const std::vector<Agent>& agents,const std::vector<Step>& step,double dt){
    std::vector<Link> links;
    const double factor=dt*60000./80.;
    for(int i=0;i<int(agents.size());++i){
        if(agents[i].fixed)continue;
        for(int j:step[i].nearby.agents){
            if(j<i && !agents[j].fixed)continue;
            Vec d=agents[i].p-agents[j].p;
            double dist=norm(d),depth=.5-dist;
            if(depth<=0)continue;
            Vec n=dist>1e-10?d/dist:Vec{i<j?-1.:1.,0};
            links.push_back({i,agents[j].fixed?-1:j,{-n.y,n.x},factor*depth});
        }
        struct Wall {int obj;double depth;Vec n;};
        std::vector<Wall> walls;
        for(auto& e:step[i].nearby.edges){
            Vec side=e.b-e.a,p=agents[i].p;
            Vec near=e.a+side*std::clamp(dot(p-e.a,side)/std::max(norm2(side),1e-30),0.,1.);
            Vec d=p-near;double dist=norm(d),depth=.25-dist;
            if(depth<=0)continue;
            Vec n=dist>1e-10?d/dist:unit(Vec{side.y,-side.x});
            auto it=std::find_if(walls.begin(),walls.end(),[&](const Wall& w){return w.obj==e.obj;});
            if(it==walls.end())walls.push_back({e.obj,depth,n});
            else if(it->depth<depth)*it={e.obj,depth,n};
        }
        for(auto& w:walls)links.push_back({i,-1,{-w.n.y,w.n.x},factor*w.depth});
    }
    return links;
}
// Implicit unilateral normal springs on the already detected contact sites.
inline Audit solve_normal(std::vector<Vec>& v,const std::vector<Link>& links,double stiffness){
    Audit out;
    out.contacts=int(links.size());out.before=40*inner(v,v);
    if(links.empty()){out.after=out.before;return out;}
    const auto rhs=v;
    const double compliance=80./(.1*.1*stiffness);
    std::vector<double> tangent(links.size()),normal(links.size());
    for(int sweep=0;sweep<4096;++sweep){
        for(size_t k=0;k<links.size();++k){
            const auto& l=links[k];
            const bool pair=l.j>=0;
            const double inverse_mass=pair?2.:1.;
            const Vec axis{l.tangent.y,-l.tangent.x};
            auto relative=[&]{return v[l.i]-(pair?v[l.j]:Vec{});};
            auto apply=[&](Vec delta){
                v[l.i]=v[l.i]+delta;
                if(pair)v[l.j]=v[l.j]-delta;
            };
            const double depth_per_step=l.a*(80./(.1*.1*60000.));
            const double old=normal[k];
            normal[k]=std::max(0.,old+(depth_per_step-dot(relative(),axis)-old*compliance)/(inverse_mass+compliance));
            apply(axis*(normal[k]-old));
            const double prev=tangent[k];
            tangent[k]=prev+(dot(relative(),l.tangent)-prev/l.a)/(inverse_mass+1./l.a);
            apply(l.tangent*(prev-tangent[k]));
        }
        if(sweep%8!=0 && sweep!=4095)continue;
        std::vector<Vec> balance=v;
        for(size_t i=0;i<v.size();++i)balance[i]=balance[i]-rhs[i];
        double gap=0;
        for(size_t k=0;k<links.size();++k){
            const auto& l=links[k];
            const Vec axis{l.tangent.y,-l.tangent.x};
            const Vec rel=v[l.i]-(l.j>=0?v[l.j]:Vec{});
            const double distance_rate=l.a*(80./(.1*.1*60000.))-dot(rel,axis);
            const double want=std::max(distance_rate,0.);
            const double n=normal[k],u=tangent[k];
            const double error=l.a*dot(rel,l.tangent)-u;
            gap+=.5*compliance*(n-want/compliance)*(n-want/compliance)+n*std::max(0.,-distance_rate);
            gap+=.5*error*error/l.a;
            const Vec reaction=l.tangent*u-axis*n;
            balance[l.i]=balance[l.i]+reaction;
            if(l.j>=0)balance[l.j]=balance[l.j]-reaction;
        }
        gap+=.5*inner(balance,balance);
        out.iterations=sweep+1;out.residual=gap;
        if(gap<=5e-9*v.size())break;
    }
    out.after=40*inner(v,v);
    if(!std::isfinite(out.after)||!std::isfinite(out.residual)||out.residual>5e-9*v.size())
        throw std::runtime_error("implicit normal-contact gap guard");
    return out;
}
}
