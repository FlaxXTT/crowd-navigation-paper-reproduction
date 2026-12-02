// The unsaturated dashpot follows lambda = a * relative tangential speed.
// A saturated contact limits the specific impulse to dt * mu * K * depth / m.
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
        throw std::runtime_error("capped damping verification failed");
    return out;
}
