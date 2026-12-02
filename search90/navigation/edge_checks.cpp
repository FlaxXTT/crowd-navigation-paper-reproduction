#include "build/physical_edge/local.cpp"
#include <iostream>
#include <stdexcept>

int main(){
    World w;
    w.rings={{{0,0},{10,0},{10,2},{0,2}}};
    Edge visible{{4,0},{5,0},0};
    Vec start{1,-1}, step{.2,.2};
    Edge parent=strategy_boundary(w,visible);
    int clipped=obstacle_decision(start,step,visible);
    int original=obstacle_decision(start,step,parent);
    if(clipped!=0 || original!=-1 || norm(parent.a-Vec{0,0})>1e-10 || norm(parent.b-Vec{10,0})>1e-10)
        throw std::runtime_error("visible feature failed to recover its parent");
    std::cout<<"fragment_decision="<<clipped<<"\nphysical_decision="<<original<<"\n";
}
