#include <fstream>
#include <iomanip>
#include <iostream>
#include "tangent.hpp"
int main(int argc,char** argv){
    if(argc!=2)return 2;
    std::ifstream f(argv[1]);f.exceptions(std::ios::badbit|std::ios::failbit);
    int n,m;double mu,before,after,old_gap,limit;f>>n>>m>>mu>>before>>after>>old_gap>>limit;
    std::vector<Vec> v(n);for(auto& p:v)f>>p.x>>p.y;
    std::vector<friction::Link> links(m);
    for(auto& l:links)f>>l.i>>l.j>>l.tangent.x>>l.tangent.y>>l.a;
    const auto a=friction::solve_stick(v,links,mu);
    if(a.residual>limit || a.after>before+1.e-8*before)throw std::runtime_error("failed certificate");
    std::cout<<std::setprecision(16)<<a.iterations<<','<<a.residual<<','<<a.after<<'\n';
}
