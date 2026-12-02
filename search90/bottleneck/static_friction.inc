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
        throw std::runtime_error("dry-contact convergence or energy guard");
    return out;
}
