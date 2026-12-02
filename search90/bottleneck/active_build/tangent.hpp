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
// Dual proximal gradient on the same convex contact objective. Wall compliance
// is handled by its exact quadratic proximal map. Pair impulses stay feasible.
// Independent primal-dual certificate with explicit stationarity residual.
inline double certified_gap(const std::vector<Vec>& rhs,const std::vector<Vec>& v,
                            const std::vector<Link>& links,const std::vector<double>& u,double ratio){
    std::vector<std::array<long double,2>> r(v.size());
    for(size_t i=0;i<v.size();++i){
        r[i]={static_cast<long double>(v[i].x)-rhs[i].x,static_cast<long double>(v[i].y)-rhs[i].y};
    }
    long double gap=0;
    for(size_t k=0;k<links.size();++k){
        const auto& l=links[k];
        const long double tx=l.tangent.x,ty=l.tangent.y,imp=u[k];
        const long double dx=static_cast<long double>(v[l.i].x)-(l.j<0?0.:v[l.j].x);
        const long double dy=static_cast<long double>(v[l.i].y)-(l.j<0?0.:v[l.j].y);
        const long double g=tx*dx+ty*dy;
        r[l.i][0]+=tx*imp;r[l.i][1]+=ty*imp;
        if(l.j>=0){
            // Use exactly the rounded cap used to define the numerical problem.
            const long double cap=ratio*l.a;
            if(std::abs(imp)>cap)throw std::runtime_error("infeasible dry impulse");
            r[l.j][0]-=tx*imp;r[l.j][1]-=ty*imp;
            gap+=cap*std::abs(g)-imp*g;
        }else{
            const long double e=l.a*g-imp;gap+=.5L*e*e/l.a;
        }
    }
    for(const auto& z:r)gap+=.5L*(z[0]*z[0]+z[1]*z[1]);
    return double(gap);
}

inline Audit sparse_fallback(const std::vector<Vec>& rhs,std::vector<Vec>& v,const std::vector<Link>& links,
                             const std::vector<double>& previous,double ratio,double tol,Audit out){
    const auto folder=::rescue_folder;
    {
        std::ofstream f(folder/"rescue_input.dat");
        f.exceptions(std::ios::badbit|std::ios::failbit);
        f<<std::setprecision(17)<<rhs.size()<<' '<<links.size()<<' '<<ratio<<' '<<tol<<'\n';
        for(auto p:rhs)f<<p.x<<' '<<p.y<<'\n';
        for(size_t k=0;k<links.size();++k){
            auto l=links[k];f<<l.i<<' '<<l.j<<' '<<l.tangent.x<<' '<<l.tangent.y<<' '<<l.a<<' '<<previous[k]<<'\n';
        }
    }
    const auto result=_wspawnlp(_P_WAIT,L"python",L"python",L"-I",L"search90/bottleneck/dual_rescue_active.py",folder.c_str(),nullptr);
    if(result!=0)throw std::runtime_error("sparse contact dual failed");
    std::ifstream f(folder/"rescue_output.dat");
    f.exceptions(std::ios::badbit|std::ios::failbit);
    std::vector<double> u(links.size());v=rhs;
    for(size_t k=0;k<u.size();++k){
        f>>u[k];auto l=links[k];
        if(!std::isfinite(u[k]))throw std::runtime_error("non-finite dual");
        v[l.i]=v[l.i]-l.tangent*u[k];
        if(l.j>=0)v[l.j]=v[l.j]+l.tangent*u[k];
    }
    out.residual=certified_gap(rhs,v,links,u,ratio);out.after=40*inner(v,v);
    if(!std::isfinite(out.residual)||out.residual>tol||!std::isfinite(out.after)||out.after>out.before+1e-8*std::max(1.,out.before))
        throw std::runtime_error("independent sparse certificate rejected");
    out.iterations+=131072;
    std::ofstream csv(folder/"sparse_calls.csv",std::ios::app);
    csv<<std::setprecision(17)<<rhs.size()<<','<<links.size()<<','<<out.residual<<','<<tol<<'\n';
    return out;
}

inline Audit finish_stick(const std::vector<Vec>& rhs,std::vector<Vec>& velocity,
                         const std::vector<Link>& links,std::vector<double> impulse,
                         double ratio,double tolerance,Audit out){
    std::vector<int> degree(rhs.size());
    for(const auto& l:links){++degree[l.i];if(l.j>=0)++degree[l.j];}
    // ||B^T x||^2 <= 2*max(degree)*||x||^2 for unit link tangents.
    const double step=1./(2.*(*std::max_element(degree.begin(),degree.end())));
    auto apply_impulses=[&](const std::vector<double>& u){
        velocity=rhs;
        for(size_t k=0;k<links.size();++k){
            const auto& l=links[k];Vec impulse_vector=l.tangent*u[k];
            velocity[l.i]=velocity[l.i]-impulse_vector;
            if(l.j>=0)velocity[l.j]=velocity[l.j]+impulse_vector;
        }
    };
    auto slip=[&](const Link& l){return dot(velocity[l.i]-(l.j>=0?velocity[l.j]:Vec{}),l.tangent);};
    std::vector<double> extrapolated=impulse,next(links.size());
    double t=1.;
    for(int iteration=1;iteration<=131072;++iteration){
        apply_impulses(extrapolated);
        for(size_t k=0;k<links.size();++k){
            const auto& l=links[k];const double proposal=extrapolated[k]+step*slip(l);
            next[k]=l.j>=0?std::clamp(proposal,-ratio*l.a,ratio*l.a):proposal/(1.+step/l.a);
        }
        if(iteration%16==0){
            apply_impulses(next);
            double gap=0;
            for(size_t k=0;k<links.size();++k){
                const auto& l=links[k];const double g=slip(l),u=next[k];
                if(l.j>=0)gap+=std::max(0.,ratio*l.a*std::abs(g)-u*g);
                else {const double e=l.a*g-u;gap+=.5*e*e/l.a;}
            }
            if(gap<=tolerance && (gap=certified_gap(rhs,velocity,links,next,ratio))<=tolerance){
                out.residual=gap;out.iterations+=iteration;out.after=40*inner(velocity,velocity);
                if(!std::isfinite(out.after)||out.after>out.before+1e-8*std::max(1.,out.before))
                    throw std::runtime_error("refined static contact energy guard");
                return out;
            }
        }
        const double next_t=(1.+std::sqrt(1.+4.*t*t))*.5;
        for(size_t k=0;k<links.size();++k)
            extrapolated[k]=next[k]+((t-1.)/next_t)*(next[k]-impulse[k]);
        impulse.swap(next);t=next_t;
    }
    return sparse_fallback(rhs,velocity,links,impulse,ratio,tolerance,out);
}
// A dry pair permits any impulse in [-mu*N*dt/m,+mu*N*dt/m] at zero slip.
// Stationary surfaces keep the selected version's viscous contact law.
inline Audit solve_stick(std::vector<Vec>& v,const std::vector<Link>& links,double mu){
    Audit out;
    out.contacts=int(links.size());
    out.before=40*inner(v,v);out.after=out.before;
    if(links.empty())return out;
    const auto rhs=v;
    std::vector<double> impulse(links.size());
    const double ratio=mu*5000./60000.;
    // Strong convexity bounds RMS velocity error by sqrt(2*gap/n).
    const double tolerance=.5*1.e-8*std::max<size_t>(1,v.size());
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
        if(gap<=tolerance && (out.residual=certified_gap(rhs,v,links,impulse,ratio))<=tolerance)break;
    }
    if(out.residual>tolerance)return finish_stick(rhs,v,links,impulse,ratio,tolerance,out);
    out.after=40*inner(v,v);
    if(!std::isfinite(out.residual)||out.residual>tolerance||!std::isfinite(out.after)||
       out.after>out.before+1.e-8*std::max(1.,out.before))
        throw std::runtime_error("dry-contact convergence or energy guard");
    return out;
}
}
