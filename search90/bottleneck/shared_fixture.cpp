#include "tangent.hpp"
#include <iostream>
int main(){
    // v1=v2 in the tangential direction, balanced by both a pair and a wall impulse.
    for(bool reverse:{false,true}){
        std::vector<Vec> v{{0,2},{0,0}};
        std::vector<friction::Link> links{{0,1,{0,1},48.},{1,-1,{0,1},1.}};
        if(reverse)std::reverse(links.begin(),links.end());
        const auto a=friction::solve_stick(v,links,.5);
        const double e=std::hypot(v[0].y-2./3.,v[1].y-2./3.);
        if(!(e<=std::sqrt(2*a.residual)+1.e-12 && e<1.5e-4))throw std::runtime_error("shared-contact exact solution");
    }
    std::cout<<"shared-contact exact solution and RMS certificate verified\n";
}
