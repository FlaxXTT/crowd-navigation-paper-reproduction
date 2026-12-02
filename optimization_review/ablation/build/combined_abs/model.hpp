#pragma once
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <vector>

struct Vec { double x=0, y=0; };
inline Vec operator+(Vec a, Vec b) {return {a.x+b.x,a.y+b.y};}
inline Vec operator-(Vec a, Vec b) {return {a.x-b.x,a.y-b.y};}
inline Vec operator*(Vec a, double b) {return {a.x*b,a.y*b};}
inline Vec operator/(Vec a, double b) {return {a.x/b,a.y/b};}
inline double dot(Vec a, Vec b) {return a.x*b.x+a.y*b.y;}
inline double cross(Vec a, Vec b) {return a.x*b.y-a.y*b.x;}
inline double norm2(Vec a) {return dot(a,a);}
inline double norm(Vec a) {return std::sqrt(norm2(a));}
inline Vec unit(Vec a) {double n=norm(a); return n>1e-12?a/n:Vec{};}
struct Edge {Vec a,b; int obj;}; // Solid to the left, free space to the right
struct World {std::vector<std::vector<Vec>> rings; std::vector<Edge> edges;}; // outer ring first
using Strategy=std::vector<signed char>; // per object: L=1, R=-1, X=0
struct Route {std::vector<Vec> points; Strategy strategy; double ref=0,att=0;}; // distances along path
struct Agent {
    int id=0; Vec p,v,dir,goal; double speed=1.2, added=0,dist=0,slow=0,last_plan=0;
    bool fixed=false,support=false; Route route;
    Vec view_velocity{}; // Relaxed motion command before contact forces or wall guards.
};
inline void update_view(Agent& agent, Vec command, double dt_over_relaxation) {
    agent.view_velocity = agent.view_velocity + (command-agent.view_velocity)*dt_over_relaxation;
    if (norm2(agent.view_velocity)>1e-24) agent.dir=unit(agent.view_velocity);
}
struct Nearby {std::vector<int> agents; std::vector<Edge> edges; const World* world=nullptr;}; // agent indices into current frame
struct LocalPlan {Vec v; Strategy s; bool found=true;};

// Planning module. Guide and target are indexed by obstacle (outer ring=0).
void setup_planner(const World& w);
Route plan(const World& w,Vec p,Vec goal,const Strategy& guide,const Strategy& target);
Vec attract(const World& w,Route& route,Vec p); // updates ref/att stations
double route_suffix(const Route& route); // length after attractor

// Local module. S has obstacles first, then agents indexed by their current frame index.
// Neighbor query initialized once per frame. Local computations use previous-frame state.
void index_agents(const std::vector<Agent>& agents);
Nearby perceive(const World& w,const std::vector<Agent>& agents,int i);
Vec streams(const std::vector<Agent>& agents,int i,const Nearby& n,Vec preferred);
double horizon(const Agent& a,const Nearby& n,Vec preferred,Vec attractor);
Strategy velocity_strategy(const World& w,const std::vector<Agent>& agents,int i,const Nearby& n,Vec v,double tau,bool include_agents);
LocalPlan avoid(const World& w,const std::vector<Agent>& agents,int i,const Nearby& n,Vec adjusted,double tau,const Strategy* target);
Vec contact(const std::vector<Agent>& agents,int i,const Nearby& n); // force, newtons
inline bool consistent(const Strategy& a,const Strategy& b) {
    for (size_t i=0;i<std::min(a.size(),b.size());++i) if (a[i]*b[i]<0) return false;
    return true;
}
