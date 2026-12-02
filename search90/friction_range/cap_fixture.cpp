#include "build/cap1/tangent.hpp"
#include <iostream>
void verify(Vec a,Vec b){if(norm(a-b)>1e-9)throw std::runtime_error("cap fixture");}
int main(){
    std::vector<Vec> v={{.2,2},{-.1,-2}};
    auto a=friction::solve_capped(v,{{0,1,{0,1},30}});
    verify(v[0],{.2,2.-.625});verify(v[1],{-.1,-2.+.625});
    v={{.25,.1},{.25,-.1}};a=friction::solve_capped(v,{{0,1,{0,1},30}});
    verify(v[0],{.25,.1/61});verify(v[1],{.25,-.1/61});
    v={{.3,2}};a=friction::solve_capped(v,{{0,-1,{0,1},30}});verify(v[0],{.3,2.-.625});
    std::cout<<"saturated pair, linear pair and wall passed\n";
}
