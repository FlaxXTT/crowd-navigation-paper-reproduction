#include "tangent.hpp"
#include <iostream>
int main(){
    using namespace friction;
    auto equal=[](double x,double y){if(!(std::abs(x-y)<1.e-8))throw std::runtime_error("contact fixture");};
    for(double mu:{.5,1.}){
        std::vector<Vec> v{{2,1},{-2,-1}};
        const Link strong{0,1,{0,1},48.};
        solve_stick(v,{strong},mu);
        equal(v[0].x,2);equal(v[1].x,-2);equal(v[0].y,0);equal(v[1].y,0);
        v={{2,1},{-2,-1}};
        solve_stick(v,{{0,1,{0,1},.6}},mu);
        equal(v[0].y,1.-.05*mu);equal(v[1].y,-v[0].y);
        v={{2,1}};
        solve_stick(v,{{0,-1,{0,1},3.}},mu);
        equal(v[0].x,2);equal(v[0].y,.25);
    }
    std::cout<<"sticking, sliding, pair momentum and wall response verified\n";
}
