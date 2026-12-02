#include <fstream>
#include <iostream>
#include <random>
#include <sstream>
#include <string>
#include "build/local.cpp"

int main(int argc,char** argv){
    if(argc!=4)return 2;
    std::ifstream scene(argv[1]),trace(argv[2]);
    std::ofstream result(argv[3]);
    int ticks,rings,guidance,requests;scene>>ticks>>rings>>guidance>>requests;
    World world;
    for(int k=0;k<rings;++k){
        int count;scene>>count;std::vector<Vec> points(count);
        for(Vec& p:points)scene>>p.x>>p.y;
        for(int j=0;j<count;++j)world.edges.push_back({points[j],points[(j+1)%count],k});
        world.rings.push_back(std::move(points));
    }
    std::vector<Vec> origins;
    std::string row;std::getline(trace,row);
    while(std::getline(trace,row)){
        std::replace(row.begin(),row.end(),',',' ');std::istringstream ss(row);
        double time,x,y;int id,arrived;ss>>time>>id>>x>>y>>arrived;
        if(time==120 && !arrived)origins.push_back({x,y});
    }
    if(origins.empty())return 3;
    const auto edge=world.edges.front();origins.push_back(edge.a);origins.push_back((edge.a+edge.b)*.5);
    std::mt19937 rng(20201203);std::uniform_real_distribution<double> x(-1,41),y(-1,21);
    walls.prepare(world);
    long long count=0,disagreements=0,random=0,rays=0,borders=0;
    for(Vec p:origins){
        SightRegion region;region.build(world,p);borders+=region.on_boundary;
        auto check=[&](Vec q){++count;disagreements+=region.contains(world,p,q)!=walls.visible(p,q);};
        for(int j=0;j<500;++j){check({x(rng),y(rng)});++random;}
        for(const Edge& e:world.edges){
            Vec a=e.a-p;
            for(double f:{.5,1.,1.5})for(double offset:{-1.e-9,0.,1.e-9}){
                check(p+a*f+Vec{-a.y,a.x}*offset);++rays;
            }
        }
    }
    result<<"origins,wall_origins,random_queries,vertex_ray_queries,all_queries,different\n"
          <<origins.size()<<','<<borders<<','<<random<<','<<rays<<','<<count<<','<<disagreements<<'\n';
    return disagreements?1:0;
}
