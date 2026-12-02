#include "kernel.hpp"
#include <iostream>
#include <stdexcept>

int main(){
    using namespace native13;
    auto check=[](double actual,double expected){
        if(actual!=expected && !(std::abs(actual-expected)<1.e-6))
            throw std::runtime_error("goal/travel cost mismatch");
    };
    check(goal_entry_time(2,0,1,0,.5),1.5);
    check(goal_entry_time(2,.5,1,0,.5),2.);
    check(goal_entry_time(2,0,-1,0,.5),std::numeric_limits<double>::infinity());
    check(goal_entry_time(2,0,0,0,.5),std::numeric_limits<double>::infinity());
    check(goal_entry_time(0,0,0,0,.5),0.);
    Agent a; WorldBase w; VanToll ca; Person body{.25f};
    a.position={0,0};a.velocity=a.pref={1,0};a.goal={2,0};a.nominal=1;
    a.neighbors.first.push_back({{3,0},{0,0},&body});
    check(ca.GetCost({1,0},&a,&w),0.);
    a.neighbors.first[0].position={2,0}; // simultaneous disk and goal entry at 1.5 s
    check(ca.GetCost({1,0},&a,&w),3.5);
    a.neighbors.first[0].position={1,0}; // before goal
    check(ca.GetCost({1,0},&a,&w),4.5);
    a.goal={2,1};a.neighbors.first[0].position={3,0};
    check(ca.GetCost({1,0},&a,&w),2.5);
    std::cout<<"goal intersection and candidate costs verified\n";
}
