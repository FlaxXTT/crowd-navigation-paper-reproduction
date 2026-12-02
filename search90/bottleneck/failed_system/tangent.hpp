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
// A dry pair permits any impulse in [-mu*N*dt/m,+mu*N*dt/m] at zero slip.
// Stationary surfaces keep the selected version's viscous contact law.
inline Audit solve_stick(std::vector<Vec>& v,const std::vector<Link>& links,double mu){
    Audit out;
    out.contacts=int(links.size());
    out.before=40*inner(v,v);out.after=out.before;
    if(links.empty())return out;
    std::vector<double> impulse(links.size());
    const double ratio=mu*5000./60000.;
    // Strong convexity bounds RMS velocity error by sqrt(2*gap/n).
    const double tolerance=.5*1.e-8*std::max<size_t>(1,v.size());
    const auto rhs=v;
    for(int sweep=0;sweep<8192;++sweep){
        for(size_t offset=0;offset<links.size();++offset){
            const size_t k=sweep%2 ? links.size()-1-offset : offset;
            const auto& l=links[k];
            const bool pair=l.j>=0;
            const Vec rel=v[l.i]-(pair?v[l.j]:Vec{});
            const double slip=dot(rel,l.tangent),old=impulse[k];
            const double next=pair?std::clamp(old+.5*slip,-ratio*l.a,ratio*l.a)
                                  :old+(slip-old/l.a)/(1.+1./l.a);
            const Vec delta=l.tangent*(next-old);
            v[l.i]=v[l.i]-delta;
            if(pair)v[l.j]=v[l.j]+delta;
            impulse[k]=next;
        }
        if(sweep%8!=0 && sweep!=8191)continue;
        double gap=0;
        for(size_t k=0;k<links.size();++k){
            const auto& l=links[k];
            const double g=dot(v[l.i]-(l.j>=0?v[l.j]:Vec{}),l.tangent);
            const double u=impulse[k];
            if(l.j>=0)gap+=std::max(0.,ratio*l.a*std::abs(g)-u*g);
            else {const double e=l.a*g-u;gap+=.5*e*e/l.a;}
        }
        out.iterations=sweep+1;out.residual=gap;
        if(gap<=tolerance)break;
    }
    out.after=40*inner(v,v);
    if(!std::isfinite(out.residual)||out.residual>tolerance||!std::isfinite(out.after)||
       out.after>out.before+1.e-8*std::max(1.,out.before))
        {
        std::ofstream f("search90/bottleneck/failed_system/state.dat");
        f<<std::setprecision(17)<<v.size()<<' '<<links.size()<<' '<<mu<<' '<<out.before<<' '<<out.after<<' '<<out.residual<<' '<<tolerance<<'\n';
        for(const auto& w:rhs)f<<w.x<<' '<<w.y<<'\n';
        for(const auto& l:links)f<<l.i<<' '<<l.j<<' '<<l.tangent.x<<' '<<l.tangent.y<<' '<<l.a<<'\n';
        throw std::runtime_error("rejected contact system saved");
    }
    return out;
}
}
