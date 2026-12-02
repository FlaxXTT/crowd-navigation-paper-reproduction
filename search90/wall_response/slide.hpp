#pragma once
#include "model.hpp"
#include <limits>

namespace wall_slide {
// Metres. Scene coordinates are O(10 m); time comparisons below use this
// position tolerance divided by the current length of the swept segment.
constexpr double xtol=1e-9;
struct Surface { Vec normal; };
inline Vec inward(Vec edge){return unit(Vec{-edge.y,edge.x});}
struct LocalCorner {
    Vec n1,n2;bool has_second=false,convex_solid=false;
    bool permits(Vec motion)const{
        const double eps=1e-12*norm(motion);
        bool a=dot(n1,motion)<=eps,b=dot(n2,motion)<=eps;
        return !has_second?a:convex_solid?(a||b):(a&&b);
    }
};
inline bool on_segment(Vec p,Vec a,Vec b){
    Vec d=b-a;const double len=norm(d);
    if(len<=xtol)return norm(p-a)<=xtol;
    double along=dot(p-a,d)/len;
    return along>=-xtol && along<=len+xtol && std::abs(cross(d,p-a))<=xtol*len;
}
inline std::vector<LocalCorner> incident(const World& w,Vec p){
    std::vector<LocalCorner> r;
    for(const auto& ring:w.rings){
        const size_t size=ring.size();
        bool vertex=false;
        for(size_t k=0;k<size;++k)if(norm2(p-ring[k])<=xtol*xtol){
            Vec a=ring[k]-ring[(k+size-1)%size],b=ring[(k+1)%size]-ring[k];
            if(norm2(a)>0 && norm2(b)>0)
                r.push_back({inward(a),inward(b),true,cross(a,b)>0});
            vertex=true;break;
        }
        if(vertex)continue;
        for(size_t k=0;k<size;++k){
            Vec a=ring[k],b=ring[(k+1)%size];
            if(norm2(b-a)>0 && on_segment(p,a,b)){r.push_back({inward(b-a),{},false,false});break;}
        }
    }
    return r;
}
inline bool allowed(const std::vector<LocalCorner>& constraints,Vec velocity){
    for(const auto& c:constraints)if(!c.permits(velocity))return false;
    return true;
}
inline Vec project_velocity(const std::vector<LocalCorner>& constraints,Vec velocity){
    if(allowed(constraints,velocity))return velocity;
    Vec best{};double loss=norm2(velocity);
    auto consider=[&](Vec n){
        // Form the projection with the tangent directly; it stays exactly
        // tangent for axis-aligned walls and avoids subtractive cancellation.
        const Vec t{-n.y,n.x},v=t*dot(t,velocity);
        if(!allowed(constraints,v))return;
        const double error=norm2(velocity-v);
        if(error<loss || (error==loss && (v.x<best.x || (v.x==best.x && v.y<best.y)))){
            best=v;loss=error;
        }
    };
    for(const auto& c:constraints){consider(c.n1);if(c.has_second)consider(c.n2);}
    return best;
}
struct Hit {double t;Vec at,next;int incident=0;};
inline bool earliest(const World& w,Vec p,Vec v,double time,Hit& result){
    Vec delta=v*time;const double travel=norm(delta);
    if(travel<=1e-15)return false;
    std::vector<double> hits;
    for(const auto& e:w.edges){
        Vec d=e.b-e.a;const double len=norm(d),den=cross(delta,d);
        if(len==0 || den>=-1e-14*travel*len)continue;
        const double t=cross(e.a-p,d)/den,u=cross(e.a-p,delta)/den;
        if(t>=-xtol/travel && t<=1+xtol/travel && u>=-xtol/len && u<=1+xtol/len)
            hits.push_back(std::clamp(t,0.,1.));
    }
    std::sort(hits.begin(),hits.end());
    for(double t:hits){
        Vec point=p+delta*t;
        auto constraints=incident(w,point);
        if(constraints.empty() || allowed(constraints,v))continue;
        int faces=0;for(const auto& c:constraints)faces+=c.has_second?2:1;
        result={t,point,project_velocity(constraints,v),faces};
        return true;
    }
    return false;
}
struct Result {
    Vec p,v,first;
    double until_first=-1,walked=0;int impacts=0,corners=0;bool limit=false;
};
inline Result respond(const World& w,Vec p,Vec v,double dt){
    Result r{p,v,p};double remaining=dt;
    // Each hit reduces speed or removes an entering component. On pathological
    // polygon sets, stop at the last verified boundary instead of tunneling.
    const int bound=int(w.edges.size())*2+2;
    for(int pass=0;pass<bound;++pass){
        if(remaining<=0 || norm2(r.v)==0)return r;
        Hit hit;
        if(!earliest(w,r.p,r.v,remaining,hit)){
            Vec d=r.v*remaining;r.p=r.p+d;r.walked+=norm(d);return r;
        }
        if(!r.impacts){r.until_first=dt-remaining+remaining*hit.t;r.first=hit.at;}
        r.walked+=norm(hit.at-r.p);r.p=hit.at;r.v=hit.next;
        remaining*=1-hit.t;++r.impacts;r.corners+=hit.incident>1;
    }
    r.limit=true;r.v={};return r;
}
// Independent point-in-ring test for final centre positions. A centre on a
// wall is admissible; no body-radius exclusion is imposed by this audit.
struct FreeSpace {
    struct Box{double x0,x1,y0,y1;};
    std::vector<Box> boxes;
    explicit FreeSpace(const World& w){
        for(auto& ring:w.rings){
            Box b{1e100,-1e100,1e100,-1e100};
            for(Vec v:ring){b.x0=std::min(b.x0,v.x);b.x1=std::max(b.x1,v.x);b.y0=std::min(b.y0,v.y);b.y1=std::max(b.y1,v.y);}
            boxes.push_back(b);
        }
    }
    bool permits(const World& w,Vec p)const{
        for(size_t i=0;i<w.rings.size();++i){
            const auto& b=boxes[i];bool inside=false,border=false;
            if(p.x>=b.x0-xtol && p.x<=b.x1+xtol && p.y>=b.y0-xtol && p.y<=b.y1+xtol){
                const auto& r=w.rings[i];
                for(size_t k=0;k<r.size();++k){
                    Vec a=r[k],c=r[(k+1)%r.size()];
                    if(on_segment(p,a,c)){border=true;break;}
                    if((a.y>p.y)!=(c.y>p.y) && p.x<a.x+(p.y-a.y)*(c.x-a.x)/(c.y-a.y))inside=!inside;
                }
            }
            if(!border && ((i==0&&!inside)||(i>0&&inside)))return false;
        }
        return true;
    }
};
}
