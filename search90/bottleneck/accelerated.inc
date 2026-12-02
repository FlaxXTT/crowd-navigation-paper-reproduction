// Dual proximal gradient on the same convex contact objective. Wall compliance
// is handled by its exact quadratic proximal map. Pair impulses stay feasible.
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
            if(gap<=tolerance){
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
    throw std::runtime_error("refined static contact gap guard");
}
