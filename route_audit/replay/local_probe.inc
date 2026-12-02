namespace obs {
// Evaluate every candidate through the frozen primitives with pruning removed. The
// simulator's actual winner is supplied separately to make ties and pruning auditable.
Str candidates(const World& w,const std::vector<Agent>& agents,int i,const Nearby& n,Vec adjusted,double tau,Vec actual){
    const Agent& a=agents[i];Vec center=unit(adjusted);
    if(norm2(center)<eps)center=unit(heading(a));
    if(norm2(center)<eps)center={1,0};
    const bool old_heading=norm2(a.v)>eps*eps;
    const double old=old_heading?signed_angle(center,a.v):0;
    std::vector<Str> result;
    for(size_t j=0;j<angles().size();++j){
        const auto& s=angles()[j];double offset=j%2?s.offset:-s.offset;
        double change=std::abs(offset-old);if(change>pi)change=2*pi-change;
        double devi=norm2(adjusted)>eps*eps?s.offset:0,prev=old_heading?change:0;
        Vec ray{center.x*s.cosine-center.y*s.sine,center.x*s.sine+center.y*s.cosine};
        for(double fraction:{.5,1.}){
            double speed=a.speed*fraction,dist=sight;Vec v=ray*speed;Str limiting="null";
            for(size_t k=0;k<n.edges.size();++k){
                Capsule capsule(a.p,n.edges[k]);double d=capsule.touching?0.:capsule.hit(ray,1.);
                if(d<dist){dist=d;limiting="{\"type\":\"edge\",\"index\":"+std::to_string(k)+",\"obstacle\":"+std::to_string(n.edges[k].obj)+"}";}
            }
            for(int idx:n.agents){
                Vec delta=agents[idx].p-a.p,rel=v-agents[idx].v; double gap=norm2(delta)-diameter*diameter;
                double d=speed*disk_time(delta,gap,rel,norm2(rel));
                if(d<dist){dist=d;limiting="{\"type\":\"agent\",\"id\":"+std::to_string(agents[idx].id)+"}";}
            }
            double lower=devi+prev+fraction-1;
            result.push_back("{\"index\":"+std::to_string(result.size())+",\"offset_rad\":"+num(offset)+",\"fraction\":"+num(fraction)+",\"v\":"+vec(v)+
               ",\"pref_angle\":"+num(devi)+",\"prev_angle\":"+num(prev)+",\"speed_term\":"+num(fraction-1)+",\"distance\":"+num(dist)+
               ",\"contact_term\":"+num(sight-dist)+",\"limiter\":"+limiting+",\"score\":"+num(lower+sight-dist)+
               ",\"chosen\":"+(norm2(actual-v)<1e-24?"true":"false")+"}");
        }
    }
    return array(result,[](const Str& s){return s;});
}
}
