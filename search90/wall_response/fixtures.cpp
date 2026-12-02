#include "slide.hpp"
#include <iostream>
#include <stdexcept>
using namespace wall_slide;
World scene(std::vector<std::vector<Vec>> rings){
    World w;w.rings=std::move(rings);
    for(int j=0;j<int(w.rings.size());++j)for(int k=0;k<int(w.rings[j].size());++k){
        const auto& ring=w.rings[j];w.edges.push_back({ring[k],ring[(k+1)%ring.size()],j});
    }
    return w;
}
int main(){
    World room=scene({{{0,0},{0,4},{4,4},{4,0}}});
    World pillar=scene({{{-5,-5},{-5,5},{5,5},{5,-5}},{{0,0},{1,0},{1,1},{0,1}}});
    int n=0;
    auto test=[&](const char* name,const World& w,Vec p,Vec v,double dt,Vec expect,Vec end_v,int impacts,double first){
        Result r=respond(w,p,v,dt);
        if(norm(r.p-expect)>1e-8 || norm(r.v-end_v)>1e-8 || r.impacts!=impacts ||
           std::abs(r.until_first-first)>1e-8 || r.limit || !FreeSpace(w).permits(w,r.p))throw std::runtime_error(name);
        std::cout<<name<<','<<r.p.x<<','<<r.p.y<<','<<r.v.x<<','<<r.v.y<<','<<r.impacts<<','<<r.until_first<<'\n';++n;
    };
    std::cout<<"case,x,y,vx,vy,impacts,first_s\n";
    test("no_wall",room,{1,1},{1,.5},1,{2,1.5},{1,.5},0,-1);
    test("oblique_slide",room,{1,1},{-2,1},1,{0,2},{0,1},1,.5);
    test("head_on",room,{1,1},{-2,0},1,{0,1},{},1,.5);
    test("existing_contact_inward",room,{0,1},{-2,1},1,{0,2},{0,1},1,0);
    test("existing_contact_outward",room,{0,1},{2,1},1,{2,2},{2,1},0,-1);
    test("existing_contact_tangent",room,{0,1},{0,1},1,{0,2},{0,1},0,-1);
    test("simultaneous_room_corner",room,{1,1},{-2,-2},1,{0,0},{},1,.5);
    test("two_successive_walls",room,{1,1},{-2,-1.5},1,{0,0},{},2,.5);
    test("outer_corner_release",room,{0,0},{1,1},1,{1,1},{1,1},0,-1);
    test("pillar_vertex_grazed",pillar,{-1,1},{2,-2},1,{1,-1},{2,-2},0,-1);
    test("pillar_corner_projection",pillar,{-.5,-1},{1,2},1,{0,1},{0,2},1,.5);
    test("pillar_corner_tie",pillar,{-1,-1},{2,2},1,{0,1},{0,2},1,.5);
    std::reverse(pillar.edges.begin(),pillar.edges.end());
    test("unordered_walls_same_hit",pillar,{-1,-1},{2,2},1,{0,1},{0,2},1,.5);
    test("on_last_instant",room,{1,1},{-1,.5},1,{0,1.5},{0,.5},1,1);
    test("retains_valid_epsilon_gap",room,{2e-8,1},{0,1},1,{2e-8,2},{0,1},0,-1);
    World diamond=scene({{{0,0},{-2,2},{0,4},{2,2}}});
    test("slanted_wall",diamond,{0,1},{-2,0},1,{-1.5,1.5},{-1,1},1,.5);
    World two_objects=scene({{{-5,0},{-5,5},{5,5},{5,0}},{{-1,.1},{0,.1},{0,3},{-1,3}}});
    test("sequential_distinct_objects",two_objects,{1,1},{-2,-1.5},1,{0,0},{},2,.5);
    test("just_short_of_contact",room,{1,1},{-1+2e-8,.5},1,{2e-8,1.5},{-1+2e-8,.5},0,-1);
    return n==18?0:1;
}
