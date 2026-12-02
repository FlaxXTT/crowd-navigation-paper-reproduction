#include "tangent.hpp"
#include <iostream>
struct Step {Nearby nearby;};
void same(Vec x,Vec y){if(norm(x-y)>1e-10)throw std::runtime_error("analytic solution mismatch");}
int main(){
    std::vector<Agent> a(2);a[0].p={.2,0};a[1].p={-.2,0};
    std::vector<Step>s(2);s[0].nearby.agents={1};s[1].nearby.agents={0};
    auto contacts=friction::collect(a,s,.1);std::vector<Vec> v={{.7,1},{.2,-1}};
    auto d=friction::solve(v,contacts);same(v[0],{.7,1./61});same(v[1],{.2,-1./61});same(v[0]+v[1],{.9,0});
    a[1].fixed=true;v={{.7,1},{}};d=friction::solve(v,friction::collect(a,s,.1));same(v[0],{.7,1./31});same(v[1],{});
    a.resize(1);s.resize(1);a[0].p={.15,0};s[0].nearby.agents.clear();s[0].nearby.edges={{{0,-1},{0,1},0}};
    v={{.3,2}};d=friction::solve(v,friction::collect(a,s,.1));same(v[0],{.3,2./31});
    v={{0,1},{0,0},{0,-1}};d=friction::solve(v,{{0,1,{0,1},30},{1,2,{0,1},30}});
    same(v[0],{0,1./31});same(v[1],{});same(v[2],{0,-1./31});
    if(d.after>d.before||d.residual>1e-9)throw std::runtime_error("energy/residual");
    std::cout<<"4 analytic tests passed; three-body residual "<<d.residual<<"\n";
}
