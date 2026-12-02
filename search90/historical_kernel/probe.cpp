#include <array>
#include <iomanip>
#include <iostream>
#ifdef INTEGRATION
#include "audit/local.cpp"
#else
#include "kernel.hpp"
#endif
using std::cout;
using namespace native13;
using V=Vector2D;

V read_vec(){double x,y;std::cin>>x>>y;return V(float(x),float(y));}

struct Recorder:VanToll {
    mutable std::vector<std::array<float,3>> trace;
    float GetCost(const V& v,native13::Agent* a,const WorldBase* w)const override{
        const float s=VanToll::GetCost(v,a,w);trace.push_back({v.x(),v.y(),s});return s;
    }
};

int main(){
    int np,nw,nfixed;
    native13::Agent a;
    native13::Person person{.25f};
    a.position=read_vec();a.velocity=read_vec();a.pref=read_vec();std::cin>>a.nominal>>np>>nw>>nfixed;
    for(int i=0;i<np;++i){V p=read_vec(),v=read_vec();a.neighbors.first.push_back({p,v,&person});}
    for(int i=0;i<nw;++i){V p=read_vec(),q=read_vec();a.neighbors.second.emplace_back(p,q);}
    WorldBase world;
    Recorder scorer;
    std::vector<std::array<float,3>> trace;
    V winner(0,0);
    if(nfixed){
        for(int j=0;j<nfixed;++j){auto v=read_vec();const float s=scorer.GetCost(v,&a,&world);(void)s;}
        trace=scorer.trace;
    }else{
#ifdef INTEGRATION
        ::World w;
        ::Nearby n;
        auto vec=[](V p){return Vec{p.x(),p.y()};};
        std::vector<::Agent> people(1);
        people[0].p=vec(a.position);people[0].v=vec(a.velocity);people[0].speed=a.nominal;
        for(auto neighbor:a.neighbors.first){
            ::Agent other;other.p=vec(neighbor.position);other.v=vec(neighbor.velocity);
            n.agents.push_back(int(people.size()));people.push_back(other);
        }
        for(auto line:a.neighbors.second)n.edges.push_back({vec(line.first),vec(line.second),0});
        const auto result=avoid(w,people,0,n,vec(a.pref),1.,nullptr);
        winner=V(result.v.x,result.v.y);
        trace=native13::captured;
#else
        const SamplingParameters params;
        const CostFunctionList objectives{{&scorer,1.f}};
        winner=scorer.ApproximateGlobalMinimumBySampling(&a,&world,params,objectives);
        trace=scorer.trace;
#endif
    }
    cout<<std::setprecision(12)<<"index,vx,vy,cost,selected,ttc,distance,angle_pref,abs_speed,angle_old\n";
    for(size_t i=0;i<trace.size();++i){
        auto candidate=trace[i];V v(candidate[0],candidate[1]);
        float t=scorer.ComputeTimeToFirstCollision(a.position,v,a.radius,a.neighbors,false);
        float dist=t==MaxFloat?5.f:std::min(5.f,t*v.magnitude());
        cout<<i<<','<<v.x()<<','<<v.y()<<','<<candidate[2]<<','<<(!nfixed&&v==winner)<<','<<t<<','<<dist<<','
            <<angle(v,a.pref)<<','<<std::abs(v.magnitude()-a.pref.magnitude())/a.pref.magnitude()<<','<<angle(v,a.velocity)<<'\n';
    }
}
