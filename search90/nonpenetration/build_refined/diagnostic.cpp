#include "project.hpp"
#include <iostream>
static Agent agent(double x,double y,bool fixed=false){Agent a;a.p={x,y};a.fixed=fixed;return a;}
void close(Vec got,Vec want){if(norm(got-want)>2e-6)std::cerr<<got.x<<" vs "<<want.x<<" delta "<<norm(got-want)<<std::endl;}
void check(std::vector<Agent> a,std::vector<Vec> q,const std::vector<Vec>& expected,World w={}){
    auto audit=hard::project(a,w,q,true);
    for(size_t i=0;i<q.size();++i)close(q[i],expected[i]);
    if(audit.pair_depth>2e-6||audit.wall_depth>2e-6||audit.wall_cross)std::cerr<<"swept "<<audit.pair_depth<<" wall "<<audit.wall_depth<<std::endl;
}
int main(){
    check({agent(-.3,0),agent(.3,0)},{{-.15,0},{.15,0}},{{-.25,0},{.25,0}});
    check({agent(-.3,0),agent(.3,0)},{{-.15,.1},{.15,.1}},{{-.25,.1},{.25,.1}});
    check({agent(-.3,0),agent(.3,0,true)},{{.1,.1},{.3,0}},{{-.2,.1},{.3,0}});
    check({agent(-.3,0),agent(.3,0)},{{.3,0},{-.3,0}},{{-.25,0},{.25,0}});
    World wall;wall.edges={{{0,1},{0,-1},0}};
    check({agent(-.3,0)},{{-.1,.1}},{{-.25,.1}},wall);
    check({agent(-1.3,0),agent(-.8,0),agent(-.3,0)},{{-1.15,0},{-.65,0},{-.15,0}},
          {{-1.25,0},{-.75,0},{-.25,0}},wall);
    std::vector<Agent> crowd;std::vector<Vec> q,expected;
    for(int i=0;i<20;++i){
        double x=-.3-.5*i;crowd.push_back(agent(x,0));q.push_back({x+.15,0});expected.push_back({x+.05,0});
    }
    check(crowd,q,expected,wall);
    std::cout<<"7 fixtures passed\n";
}

