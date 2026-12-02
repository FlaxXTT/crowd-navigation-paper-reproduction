#pragma once
#include "model.hpp"
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <map>
#include <sstream>
#include <string>

namespace obs {
using Str=std::string;
inline Str num(double x) {std::ostringstream o;o<<std::setprecision(17)<<x;return o.str();}
inline Str vec(Vec v) {return "["+num(v.x)+","+num(v.y)+"]";}
inline Str str(const Str& s) {return "\""+s+"\"";}
template<class Range,class F> Str array(const Range& r,F f) {
    Str s="["; bool first=true;
    for(const auto& v:r){if(!first)s+=",";s+=f(v);first=false;}return s+"]";
}
inline Str points(const std::vector<Vec>& r) {return array(r,vec);}
template<class Range> Str ints(const Range& r){return array(r,[](auto x){return std::to_string(int(x));});}
inline Str edge(const Edge& e){return "{\"a\":"+vec(e.a)+",\"b\":"+vec(e.b)+",\"obj\":"+std::to_string(e.obj)+"}";}
inline Str agent(const Agent& a){return "{\"id\":"+std::to_string(a.id)+",\"p\":"+vec(a.p)+",\"v\":"+vec(a.v)+",\"dir\":"+vec(a.dir)+",\"preferred_speed\":"+num(a.speed)+",\"goal\":"+vec(a.goal)+",\"radius\":0.25}";}
inline bool capture=false;
inline Str graph_branch,output_branch,geometry_data;
inline std::map<std::pair<Str,int>,int> rejected;
inline std::filesystem::path folder;
inline int selected=10,reject_tick=-1,state_tick=-1;
inline std::vector<int> probe_ticks;
inline bool is_probe(int tick){return std::find(probe_ticks.begin(),probe_ticks.end(),tick)!=probe_ticks.end();}
inline std::ofstream frames,paths;
inline void open(const std::filesystem::path& base){
    folder=base;frames.open(base/"frames_id.jsonl");paths.open(base/"paths.jsonl");
    if(const char* x=std::getenv("AUDIT_ID"))selected=std::stoi(x);
    if(const char* x=std::getenv("AUDIT_REJECT"))reject_tick=std::stoi(x);
    if(const char* x=std::getenv("AUDIT_STATE_TICK"))state_tick=std::stoi(x);
    if(const char* x=std::getenv("AUDIT_PROBES")){
        std::stringstream input(x);Str s;while(std::getline(input,s,','))probe_ticks.push_back(std::stoi(s));
    }
}
inline void reset_query(){graph_branch="enter";output_branch="infeasible";geometry_data="null";rejected.clear();}
Str cut_catalog();
std::vector<int> cut_seq(const std::vector<Vec>& p);
Str candidates(const World&,const std::vector<Agent>&,int,const Nearby&,Vec,double,Vec);
inline std::vector<Vec> remain(Vec p,Vec att,const Route& route){
    std::vector<Vec> out{p}; auto append=[&](Vec v){if(norm2(out.back()-v)>1e-26)out.push_back(v);};
    append(att); double s=0;
    for(size_t j=1;j<route.points.size();++j){
        s+=norm(route.points[j]-route.points[j-1]);
        if(s>route.att+1e-11)append(route.points[j]);
    }
    return out;
}
struct Frame {
    Vec p0,v0,dir0;double d0=0,last0=0;
    int key0=-1,key5=-1,key10=-1;
    double ref5=0,station5=0;
    Str oldseq="[]",newseq="[]",conflicts="[]",status="none",branch="none",shape="none";
    bool accept5=false,accept10=false;
};
inline Frame f;
inline std::vector<std::vector<Vec>> versions;
inline int version(const Route& r){
    for(size_t i=0;i<versions.size();++i)
        if(versions[i].size()==r.points.size() && std::equal(r.points.begin(),r.points.end(),versions[i].begin(),
             [](Vec a,Vec b){return a.x==b.x && a.y==b.y;})) return int(i);
    int key=int(versions.size());versions.push_back(r.points);
    paths<<"{\"key\":"<<key<<",\"points\":"<<points(r.points)<<",\"cuts\":"<<ints(cut_seq(r.points))<<"}\n";
    return key;
}
inline Str disagreements(const World& world,const std::vector<Agent>& list,const Strategy& sa,const Strategy& sc){
    std::vector<Str> hits;
    for(size_t j=0;j<std::min(sa.size(),sc.size());++j)if(sa[j]*sc[j]<0){
        bool wall=j<world.rings.size();
        hits.push_back("{\"type\":"+str(wall?"obstacle":"agent")+",\"id\":"+std::to_string(wall?int(j):list[j-world.rings.size()].id)+",\"sa\":"+std::to_string(sa[j])+",\"sc\":"+std::to_string(sc[j])+"}");
    }return array(hits,[](const Str& x){return x;});
}
inline Str query(const World& w,Vec p,Vec goal,const Strategy& g,const Strategy& t){
    capture=true;reset_query();auto r=plan(w,p,goal,g,t);capture=false;
    Str reject=array(rejected,[](const auto& item){
        return "{\"search\":"+str(item.first.first)+",\"cut\":"+std::to_string(item.first.second)+",\"count\":"+std::to_string(item.second)+"}";
    });
    return "{\"graph\":"+str(graph_branch)+",\"output\":"+str(output_branch)+",\"points\":"+points(r.points)+",\"cuts\":"+ints(cut_seq(r.points))+",\"pruned\":"+reject+",\"corridor\":"+geometry_data+"}";
}
}
