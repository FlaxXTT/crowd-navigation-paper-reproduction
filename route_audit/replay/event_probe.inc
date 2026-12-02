if(obs::is_probe(tick) && a.id==obs::selected){
    auto old=obs::remain(a.p,z.att,a.route);
    const auto cuts=obs::cut_catalog();
    const auto relaxed=obs::query(world,a.p,a.goal,scene.guide,{});
    const auto constrained=obs::query(world,a.p,a.goal,scene.guide,sc);
    std::ofstream event_file(obs::folder/("event_"+std::to_string(tick)+".json"));
    event_file<<"{\"tick\":"<<tick<<",\"t\":"<<obs::num(t)<<",\"id\":"<<a.id
       <<",\"agent\":"<<obs::agent(a)<<",\"radius\":0.25,\"dt\":0.1,\"dist0\":"<<obs::num(a.dist)
       <<",\"att\":"<<obs::vec(z.att)<<",\"pref\":"<<obs::vec(z.pref)<<",\"adjusted\":"<<obs::vec(z.adj)
       <<",\"next\":"<<obs::vec(z.next)<<",\"tau\":"<<obs::num(z.tau)<<",\"sa\":"<<obs::ints(z.sa)<<",\"sc\":"<<obs::ints(sc)
       <<",\"sf\":"<<obs::ints(z.sf)<<",\"guide\":"<<obs::ints(scene.guide)
       <<",\"frame_agent_ids\":"<<obs::array(agents,[](const Agent& q){return std::to_string(q.id);})
       <<",\"conflicts\":"<<obs::f.conflicts<<",\"last_plan\":"<<obs::num(a.last_plan)<<",\"cooldown\":"<<obs::num(config.cooldown*dt)
       <<",\"W\":\"Infinity\",\"nearby_agents\":"<<obs::array(z.nearby.agents,[&](int idx){return obs::agent(agents[idx]);})
       <<",\"nearby_edges\":"<<obs::array(z.nearby.edges,obs::edge)<<",\"world\":"<<obs::array(world.rings,obs::points)
       <<",\"cuts\":"<<cuts<<",\"old_route_points\":"<<obs::points(a.route.points)<<",\"old_ref\":"<<obs::num(a.route.ref)
       <<",\"old_att_station\":"<<obs::num(a.route.att)<<",\"old_remaining\":"<<obs::points(old)
       <<",\"old_cuts\":"<<obs::ints(obs::cut_seq(old))<<",\"relaxed\":"<<relaxed<<",\"constrained\":"<<constrained
       <<",\"candidates\":"<<obs::candidates(world,agents,i,z.nearby,z.adj,z.tau,z.next)<<"}\n";
}
