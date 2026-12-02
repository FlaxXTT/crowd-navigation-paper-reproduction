#define main original_simulator_main
#include "../../experiment/sim.cpp"
#undef main

int main(int argc,char** argv){
    if(argc!=2)return 2;
    Scene scene=load(argv[1]);
    setup_planner(scene.world);
    const auto& lead=scene.requests[0];
    auto route=plan(scene.world,lead.start,lead.goal,scene.guide,{});
    std::cout<<std::setprecision(15)<<"i,x,y\n";
    for(size_t i=0;i<route.points.size();++i)
        std::cout<<i<<','<<route.points[i].x<<','<<route.points[i].y<<'\n';
}
