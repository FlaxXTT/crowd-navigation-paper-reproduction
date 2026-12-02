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
// The unsaturated dashpot follows lambda = a * relative tangential speed.
// A saturated contact limits the specific impulse to dt * mu * K * depth / m.
// Primal fallback for exactly the same Huber contact potential. Its Hessian
// has the original dashpot only at unsaturated contacts, plus the identity.
inline Audit refine_capped(const std::vector<Vec>& rhs,std::vector<Vec>& x,const std::vector<Link>& links,Audit out){
    constexpr double ratio=5000./240000.;
    std::vector<Vec> F,p,Hp,r,correction,candidate;
    std::vector<Link> free;
    auto gradient=[&](const std::vector<Vec>& u,std::vector<Vec>& grad,std::vector<Link>* active){
        if(active)active->clear();
        grad=u;for(size_t i=0;i<u.size();++i)grad[i]=grad[i]-rhs[i];
        for(const auto& l:links){
            double speed=dot(u[l.i]-(l.j<0?Vec{}:u[l.j]),l.tangent);
            double limit=ratio*l.a,impulse=std::clamp(l.a*speed,-limit,limit);
            grad[l.i]=grad[l.i]+l.tangent*impulse;
            if(l.j>=0)grad[l.j]=grad[l.j]-l.tangent*impulse;
            if(active&&std::abs(speed)<ratio)active->push_back(l);
        }
        return std::sqrt(inner(grad,grad));
    };
    for(int step=0;step<64;++step){
        double normF=gradient(x,F,&free);
        if(normF<1e-10){out.residual=normF;break;}
        r=F;p=r;correction.assign(x.size(),Vec{});double rr=inner(r,r);
        for(size_t k=0;k<4*x.size()+32 && rr>1e-24;++k){
            apply(p,free,Hp);
            double alpha=rr/inner(p,Hp);
            for(size_t i=0;i<x.size();++i){correction[i]=correction[i]+p[i]*alpha;r[i]=r[i]-Hp[i]*alpha;}
            double next=inner(r,r),beta=next/rr;
            for(size_t i=0;i<x.size();++i)p[i]=r[i]+p[i]*beta;
            rr=next;
        }
        bool accepted=false;
        for(double scale=1;scale>=1./1048576;scale*=.5){
            candidate=x;
            for(size_t i=0;i<x.size();++i)candidate[i]=candidate[i]-correction[i]*scale;
            if(gradient(candidate,r,nullptr)<normF){x.swap(candidate);accepted=true;break;}
        }
        if(!accepted)break;
        ++out.iterations;
    }
    out.residual=gradient(x,F,nullptr);out.after=40*inner(x,x);
    if(!std::isfinite(out.after)||out.residual>1e-9||out.after>out.before+1e-9*std::max(1.,out.before))
        throw std::runtime_error("primal capped damping verification failed");
    return out;
}

inline Audit solve_capped(std::vector<Vec>& velocity,const std::vector<Link>& links){
    Audit out;out.contacts=int(links.size());out.before=40*inner(velocity,velocity);out.after=out.before;
    if(links.empty())return out;
    const auto rhs=velocity;
    std::vector<double> impulse(links.size());
    constexpr double cap_ratio=5000./240000.; // mu=1
    const double target=1e-9;
    for(int iteration=0;iteration<4096;++iteration){
        double largest=0;
        for(size_t k=0;k<links.size();++k){
            const auto& c=links[k];const double cap=c.a*cap_ratio;
            Vec rel=velocity[c.i]-(c.j<0?Vec{}:velocity[c.j]);
            double diagonal=(c.j<0?1.:2.)+1./c.a;
            double next=std::clamp(impulse[k]+(dot(rel,c.tangent)-impulse[k]/c.a)/diagonal,-cap,cap);
            double delta=next-impulse[k];
            velocity[c.i]=velocity[c.i]-c.tangent*delta;
            if(c.j>=0)velocity[c.j]=velocity[c.j]+c.tangent*delta;
            impulse[k]=next;largest=std::max(largest,std::abs(delta));
        }
        out.iterations=iteration+1;
        if(largest>1e-10 && iteration!=4095)continue;
        out.residual=0;
        for(size_t k=0;k<links.size();++k){
            const auto& c=links[k];double cap=c.a*cap_ratio;
            Vec rel=velocity[c.i]-(c.j<0?Vec{}:velocity[c.j]);
            double required=std::clamp(c.a*dot(rel,c.tangent),-cap,cap);
            out.residual=std::max(out.residual,std::abs(required-impulse[k]));
        }
        if(out.residual<=target)break;
    }
    out.after=40*inner(velocity,velocity);
    if(!std::isfinite(out.after)||out.after>out.before+1e-9*std::max(1.,out.before)||out.residual>target)
        return refine_capped(rhs,velocity,links,out);
    return out;
}

template<class Step>
std::vector<Link> collect(const std::vector<Agent>& agents,const std::vector<Step>& step,double dt){
    std::vector<Link> links;
    const double factor=dt*240000./80.;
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
}
