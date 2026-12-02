#include "kernel.hpp"
#include <iostream>
#include <stdexcept>

int main(int argc,char** argv){
    if(argc!=4)return 2;
    bool wall=std::stoi(argv[1]),signed_cost=std::stoi(argv[2]),nominal=std::stoi(argv[3]);
    using namespace native13;
    VanToll cost;
    auto check=[](double actual,double expected){
        if(!(std::abs(actual-expected)<=2.e-5))throw std::runtime_error(
            std::to_string(actual)+" expected "+std::to_string(expected));
    };
    for(int offset : {0,8}){
        for(bool reversed : {false,true}){
            Vector2D a(offset+1.5f,0),b(offset,0),p(offset,.5f),v(1,-.25f);
            if(reversed)std::swap(a,b);
            float t=cost.ComputeTimeToCollision_LineSegment(p,v,.25f,{a,b});
            check(t,wall?1.:(26.-std::sqrt(13.))/17.);
            check(cost.ComputeTimeToCollision_LineSegment({offset+.75f,.5f},{0,-.25f},.25f,{a,b}),1.);
        }
    }
    Agent agent;
    WorldBase world;
    agent.velocity=agent.pref={1,0};
    agent.nominal=1;
    check(cost.GetCost({.5f,0},&agent,&world)-cost.GetCost({1,0},&agent,&world),signed_cost?-.5:.5);
    agent.pref={.75f,0};
    check(cost.GetCost({.5f,0},&agent,&world),nominal?-.5:signed_cost?-1./3:1./3);
    std::cout<<"pass\n";
}
