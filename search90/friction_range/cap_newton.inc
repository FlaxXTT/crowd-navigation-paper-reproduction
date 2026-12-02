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
