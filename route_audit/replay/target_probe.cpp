// Read the world rings, frame-start location, goal, guide and target from stdin.
#include "audit.hpp"
#include <iostream>
int main(){
    int num_rings;
    if(!(std::cin>>num_rings))return 1;
    World w;w.rings.resize(num_rings);
    for(int i=0;i<num_rings;++i){
        size_t count;std::cin>>count;
        auto& ring=w.rings[i];ring.resize(count);
        for(auto& p:ring)std::cin>>p.x>>p.y;
        for(size_t j=0;j<count;++j)w.edges.push_back({ring[j],ring[(j+1)%count],i});
    }
    Vec p,g;std::cin>>p.x>>p.y>>g.x>>g.y;
    auto read_strategy=[](){
        size_t count;std::cin>>count;Strategy target(count);
        for(auto& side:target){int v;std::cin>>v;side=static_cast<signed char>(v);}
        return target;
    };
    Strategy guide=read_strategy();int n;std::cin>>n;setup_planner(w);
    while(n--){
        auto t=read_strategy();std::cout<<obs::query(w,p,g,guide,t)<<"\n";
    }
    return std::cin.fail()?2:0;
}
