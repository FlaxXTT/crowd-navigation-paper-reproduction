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
