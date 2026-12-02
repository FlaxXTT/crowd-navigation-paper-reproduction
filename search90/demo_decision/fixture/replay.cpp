#include "model.hpp"
#include <fstream>
#include <iomanip>
#include <iostream>
#include <limits>
#include <string>

static double point_segment(Vec p,Vec a,Vec b){
    Vec d=b-a;double den=norm2(d);
    double u=den?std::clamp(dot(p-a,d)/den,0.,1.):0.;
    return norm(p-(a+d*u));
}
static double segment_distance(Vec a,Vec b,Vec c,Vec d){
    double den=cross(b-a,d-c);
    if(std::abs(den)>1e-15){
        double u=cross(c-a,d-c)/den,v=cross(c-a,b-a)/den;
        if(u>=0&&u<=1&&v>=0&&v<=1)return 0.;
    }
    return std::min({point_segment(a,c,d),point_segment(b,c,d),point_segment(c,a,b),point_segment(d,a,b)});
}

int main(int argc,char** argv){
    if(argc<2 || argc>3)return 2;
    std::ifstream input(argv[1]);
    input.exceptions(std::ios::badbit|std::ios::failbit);
    int ticks,nrings,ng,nreq;input>>ticks>>nrings>>ng>>nreq;
    if(nrings!=5||ng!=0||nreq!=1)return 2;
    World w;
    for(int k=0;k<nrings;++k){
        int n;input>>n;std::vector<Vec> ring(n);
        for(auto& p:ring)input>>p.x>>p.y;
        for(int i=0;i<n;++i)w.edges.push_back({ring[i],ring[(i+1)%n],k});
        w.rings.push_back(ring);
    }
    int tick;Vec start,goal;input>>tick>>start.x>>start.y>>goal.x>>goal.y;
    setup_planner(w);
    bool solved=false;
    std::cout<<std::setprecision(13)<<"small_sign,vertices,path_small_sign,slit_x_at_y6_5,length_m,min_clearance_m\n";
    for(int sign:{-1,0,1}){
        Strategy target(nrings);target[2]=sign;
        auto route=plan(w,start,goal,{},target);
        double x=std::numeric_limits<double>::quiet_NaN(),length=0.,clear=std::numeric_limits<double>::infinity();
        for(size_t k=1;k<route.points.size();++k){
            Vec a=route.points[k-1],b=route.points[k];
            length+=norm(b-a);
            for(const auto& edge:w.edges)clear=std::min(clear,segment_distance(a,b,edge.a,edge.b));
            if(std::isnan(x)&&std::abs(b.y-a.y)>1e-12){
                double u=(6.5-a.y)/(b.y-a.y);
                if(u>=0&&u<=1)x=a.x+(b.x-a.x)*u;
            }
        }
        int actual=route.strategy.size()>2?route.strategy[2]:0;
        bool connected=!route.points.empty()&&norm(route.points.front()-start)<1e-8&&norm(route.points.back()-goal)<1e-8;
        if(!connected)clear=std::numeric_limits<double>::quiet_NaN();
        std::cout<<sign<<','<<route.points.size()<<','<<actual<<','<<x<<','<<length<<','<<clear<<'\n';
        if(sign==-1)solved=connected&&actual==-1&&x>3.49&&x<3.51&&clear>=.49999;
    }
    if(argc==3 && std::string(argv[2])=="--expect-west" && !solved)return 1;
    return 0;
}
