#include "tangent.hpp"
#include <iostream>
int main(){
    const double depth=.05;
    const double a=depth*.1*60000./80.;
    for(double stiffness:{5000.,20000.}){
        const double compliance=80./(.01*stiffness);
        auto check=[](double x,double y){if(!(std::abs(x-y)<1e-7))throw std::runtime_error("incorrect implicit contact");};
        std::vector<Vec> pair{{-1.,0.},{1.,0.}};
        friction::solve_normal(pair,{{0,1,{0,1},a}},stiffness);
        const double impulse=(depth/.1+2.)/(2.+compliance);
        check(pair[0].x,-1.+impulse);check(pair[1].x,1.-impulse);
        pair={{1.,0.},{-1.,0.}};
        friction::solve_normal(pair,{{0,1,{0,1},a}},stiffness);
        check(pair[0].x,1.);check(pair[1].x,-1.);
        std::vector<Vec> wall{{-1.,0.}};
        friction::solve_normal(wall,{{0,-1,{0,1},a}},stiffness);
        check(wall[0].x,-1.+(depth/.1+1.)/(1.+compliance));
    }
    std::cout<<"approach, separation and wall fixtures verified\n";
}
