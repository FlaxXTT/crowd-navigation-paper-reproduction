#include "model.hpp"
#include <iomanip>
#include <iostream>
#include <stdexcept>
#include <string>

namespace {
void expect(Vec actual,Vec expected,const char* label){
    if(norm(actual-expected)>1e-9){
        std::cerr<<label<<" actual=("<<actual.x<<','<<actual.y<<") expected=("
                 <<expected.x<<','<<expected.y<<")\n";
        throw std::runtime_error(label);
    }
}

void corner(bool witness){
    std::vector<Vec> ring{{0,0},{0,10},{10,10},{10,0}};
    for(int shift=0;shift<4;++shift){
        World w;
        w.rings.push_back(ring);
        for(size_t j=0;j<ring.size();++j)w.edges.push_back({ring[j],ring[(j+1)%ring.size()],0});
        std::vector<Agent> agents(1);
        Agent& a=agents[0];
        a.p={.2,.2};a.goal={8,8};a.dir=unit(a.goal-a.p);
        index_agents(agents);
        Nearby n=perceive(w,agents,0);
        Vec preferred=a.dir*a.speed;
        double tau=horizon(a,n,preferred,a.goal);
        Vec desired=avoid(w,agents,0,n,preferred,tau,nullptr).v;
        Vec f=contact(agents,0,n);
        Vec v=a.v+((desired-a.v)/.25+f/80.0)*.1;
        Vec p=a.p+v*.1;
        std::cout<<"shift="<<shift<<" edges="<<n.edges.size()<<" F=("<<f.x<<','<<f.y
                 <<") vnew=("<<desired.x<<','<<desired.y<<") p=("<<p.x<<','<<p.y<<")\n";
        if(!witness){
            if(n.edges.size()!=2)throw std::runtime_error("unexpected wall count");
            expect(desired,a.dir*.6,"selected velocity");
            expect(f,{100,100},"two distinct contacts on one object");
            expect(p,a.p+(a.dir*.6/.25+Vec{100,100}/80.)*.01,"one integration step");
        }
        std::rotate(ring.begin(),ring.begin()+1,ring.end());
    }
}

Vec wall_force(Vec p,const std::vector<Edge>& edges){
    std::vector<Agent> agents(1);
    agents[0].p=p;
    Nearby n;
    n.edges=edges;
    return contact(agents,0,n);
}
}

int main(int argc,char** argv){
    try{
        std::cout<<std::setprecision(12);
        bool witness=argc==2 && std::string(argv[1])=="--witness";
        corner(witness);
        if(witness)return 0;
        const Edge left{{0,1},{0,0},0}, bottom{{0,0},{1,0},0};
        const Vec outside{-.1,-.1};
        const Vec vertex_force=unit(outside)*(2000*(.25-norm(outside)));
        expect(wall_force(outside,{left,bottom}),vertex_force,"shared convex vertex");
        expect(wall_force(outside,{bottom,left,bottom}),vertex_force,"duplicated convex vertex");
        expect(wall_force({0,0},{left,bottom,bottom}),unit(Vec{-1,-1})*500,"zero-distance vertex");
        const Edge whole{{1,0},{-1,0},0};
        const Edge first{{1,0},{0,0},0},second{{0,0},{-1,0},0};
        const Edge overlap1{{1,0},{-.02,0},0},overlap2{{.07,0},{-1,0},0};
        for(double x:{-.1,0.,.1}){
            Vec p{x,.2};
            expect(wall_force(p,{whole}),{0,100},"straight wall");
            expect(wall_force(p,{first,second}),{0,100},"subdivided straight wall");
            expect(wall_force(p,{second,first,first}),{0,100},"reordered duplicated subdivision");
            expect(wall_force(p,{overlap1,overlap2}),{0,100},"overlapping clipped pieces");
        }
        expect(wall_force({0,.3},{whole}),{},"separated wall");
        expect(wall_force({0,.25},{whole}),{},"tangent wall");
        std::cout<<"All contact checks passed\n";
        return 0;
    }catch(const std::exception& e){
        std::cerr<<e.what()<<'\n';
        return 1;
    }
}
