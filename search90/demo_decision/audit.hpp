#include <sstream>
#include <cstdlib>
#include <limits>
std::vector<int> audit_cuts(const std::vector<Vec>& points);
double audit_ttc(const World& world,Vec p,Vec v,int& oid);
std::string audit_symbol(int v){return v==0?"X":(v>0?"L":"R");}
std::string audit_strategy(const Strategy& s,const std::vector<Agent>& agents,size_t objects){
    std::ostringstream o;
    for(size_t k=0;k<s.size();++k)if(s[k]){
        if(o.tellp()>0)o<<"|";
        if(k<objects)o<<"o"<<k;else o<<"a"<<agents.at(k-objects).id;
        o<<"="<<audit_symbol(s[k]);
    }
    return o.str();
}
std::string audit_conflicts(const Strategy& s,const Strategy& r,const std::vector<Agent>& agents,size_t objects){
    std::ostringstream o;
    for(size_t k=0;k<std::min(s.size(),r.size());++k)if(s[k]*r[k]<0){
        if(o.tellp()>0)o<<"|";
        if(k<objects)o<<"o"<<k;else o<<"a"<<agents.at(k-objects).id;
        o<<"="<<audit_symbol(s[k])<<">"<<audit_symbol(r[k]);
    }
    return o.str();
}
std::vector<Vec> audit_suffix(const std::vector<Vec>& points,double station){
    if(points.empty())return {};
    double traversed=0;
    for(size_t i=1;i<points.size();++i){
        double len=norm(points[i]-points[i-1]);
        if(len>1e-12 && traversed+len>=station){
            std::vector<Vec> suffix{points[i-1]+(points[i]-points[i-1])*((station-traversed)/len)};
            suffix.insert(suffix.end(),points.begin()+i,points.end());
            return suffix;
        }
        traversed+=len;
    }
    return {points.back()};
}
std::string audit_signature(const std::vector<Vec>& pts){
    std::ostringstream s;
    for(int c:audit_cuts(pts)){if(s.tellp()>0)s<<"|";s<<c;}
    return s.str();
}
double audit_length(const std::vector<Vec>& p){
    double d=0;
    for(size_t i=1;i<p.size();++i)d+=norm(p[i]-p[i-1]);
    return d;
}
double audit_cross(const std::vector<Vec>& path,bool horizontal,double z){
    for(size_t i=1;i<path.size();++i){
        Vec a=path[i-1],b=path[i];double p=horizontal?a.y:a.x,q=horizontal?b.y:b.x;
        if(std::abs(q-p)<1e-10)continue;
        double u=(z-p)/(q-p);
        if(u<0||u>1)continue;
        return horizontal?a.x+(b.x-a.x)*u:a.y+(b.y-a.y)*u;
    }
    return std::numeric_limits<double>::quiet_NaN();
}
void audit_plan_row(std::ofstream& f,double t,const char* name,const Route& r,const std::vector<Agent>& agents,size_t n){
    auto tail=audit_suffix(r.points,r.ref);
    f<<t<<','<<name<<','<<r.points.size()<<','<<r.ref<<','<<r.att<<','<<audit_length(r.points)<<','<<audit_length(tail)
     <<','<<route_suffix(r)<<','<<audit_signature(r.points)<<','<<audit_signature(tail)<<','
     <<audit_strategy(r.strategy,agents,n)<<','<<audit_cross(tail,true,6.5)<<','<<audit_cross(tail,false,11.5)<<'\n';
}
