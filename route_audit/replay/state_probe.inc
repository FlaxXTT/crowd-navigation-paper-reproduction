if(tick==obs::state_tick){
    std::ofstream state(obs::folder/"frame_start_state.jsonl");
    state<<"{\"tick\":"<<tick<<",\"admitted\":"<<admitted<<",\"due\":"<<due
         <<",\"arrived\":"<<totals.arrived<<",\"wall_guard\":"<<totals.wall_guard
         <<",\"path_fail\":"<<totals.path_fail<<",\"strict_empty\":"<<totals.strict_empty<<",\"dist\":"<<obs::num(totals.dist)<<"}\n";
    for(const auto& a:agents){
        state<<"{\"state\":"<<obs::agent(a)<<",\"fixed\":"<<int(a.fixed)<<",\"support\":"<<int(a.support)
             <<",\"added\":"<<obs::num(a.added)<<",\"dist\":"<<obs::num(a.dist)<<",\"slow\":"<<obs::num(a.slow)
             <<",\"last_plan\":"<<obs::num(a.last_plan)<<",\"points\":"<<obs::points(a.route.points)
             <<",\"strategy\":"<<obs::ints(a.route.strategy)<<",\"ref\":"<<obs::num(a.route.ref)<<",\"att\":"<<obs::num(a.route.att)<<"}\n";
    }
}
