#include "kernel.hpp"
#include <iostream>
#include <stdexcept>
int main(int argc,char** argv){
    if(argc!=2)return 2;
    using namespace native13;
    std::string mode=argv[1];
    VanToll cost;Person person{.25f};
    auto near=[](float actual,float expected){
        if(actual!=expected && std::abs(actual-expected)>.00001)
            throw std::runtime_error("TTC "+std::to_string(actual)+" expected "+std::to_string(expected));
        if(std::isnan(actual))throw std::runtime_error("NaN TTC");
    };
    near(cost.ComputeTimeToCollision({0,0},{1,0},.25f,{2,0},{1,0},.25f),MaxFloat);
    near(cost.ComputeTimeToCollision({0,0},{2,0},.25f,{2,.5f},{0,0},.25f),1.f);
    NeighborList n;
    n.first.push_back({{-.25f,0},{0,0},&person});
    n.first.push_back({{2,0},{0,0},&person});
    const bool skip_all=mode=="ignore_all";
    near(cost.ComputeTimeToFirstCollision({0,0},{1,0},.25f,n,skip_all),mode=="roots"?0.f:1.5f);
    n.first[0].position={.25f,0};
    near(cost.ComputeTimeToFirstCollision({0,0},{1,0},.25f,n,skip_all),skip_all?1.5f:0.f);
    std::cout<<mode<<" fixtures passed\n";
}
