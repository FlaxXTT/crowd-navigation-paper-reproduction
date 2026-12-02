LocalPlan avoid(const World& w,const std::vector<Agent>& agents,int i,const Nearby& n,Vec adjusted,double tau,const Strategy* target){
    namespace h=native13;
    auto to_float=[](Vec v){return Vector2D(float(v.x),float(v.y));};
    const auto& a=agents[i];
    const h::Person body{.25f};
    thread_local h::Agent focal;
    focal.position=to_float(a.p); focal.velocity=to_float(a.v); focal.pref=to_float(adjusted); focal.nominal=float(a.speed);
    focal.neighbors.first.clear();focal.neighbors.second.clear();
    for(int j:n.agents)focal.neighbors.first.push_back({to_float(agents[j].p),to_float(agents[j].v),&body});
    for(const auto& e:n.edges)focal.neighbors.second.push_back({to_float(e.a),to_float(e.b)});
    thread_local h::Filter objective;
    thread_local h::CostFunctionList costs{{&objective,1.0f}};
    const h::SamplingParameters sampling;
    const h::WorldBase world;
    objective.best=h::MaxFloat;
    if(target){
        objective.accepts=[&](const Vector2D& v){
            return consistent(velocity_strategy(w,agents,i,n,{v.x(),v.y()},tau,true),*target);
        };
    }else objective.accepts={};
    const auto best=objective.ApproximateGlobalMinimumBySampling(&focal,&world,sampling,costs);
    Vec v{best.x(),best.y()};
    return {v,target?velocity_strategy(w,agents,i,n,v,tau,true):Strategy{},!best.isZero()};
}
