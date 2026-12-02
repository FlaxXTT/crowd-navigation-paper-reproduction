#include "search90/contact_search/history/feb13_vector2D.h"
#include "model.hpp"
#include <limits>
#include <numeric>
#include <utility>

namespace {
constexpr double pi=3.14159265358979323846, eps=1e-10;
constexpr double radius=.25, diameter=2*radius, sight=5.0, stream_range=8.0;
constexpr double inf=std::numeric_limits<double>::infinity();
Vec rotate(Vec a,double angle){
    const double c=std::cos(angle),s=std::sin(angle);
    return {a.x*c-a.y*s,a.x*s+a.y*c};
}
double signed_angle(Vec a,Vec b){return std::atan2(cross(a,b),dot(a,b));}
Vec nearest(Vec p,Vec a,Vec b){
    Vec e=b-a;
    return a+e*std::clamp(dot(p-a,e)/std::max(norm2(e),1e-30),0.0,1.0);
}
struct Box {
    Vec lo={inf,inf},hi={-inf,-inf};
    void add(Vec p){
        lo={std::min(lo.x,p.x),std::min(lo.y,p.y)};
        hi={std::max(hi.x,p.x),std::max(hi.y,p.y)};
    }
    void add(const Box& b){add(b.lo);add(b.hi);}
    double dist2(Vec p)const {
        const double dx=std::max({lo.x-p.x,0.0,p.x-hi.x}),dy=std::max({lo.y-p.y,0.0,p.y-hi.y});
        return dx*dx+dy*dy;
    }
    bool intersects(const Box& b)const {
        return lo.x<=b.hi.x && hi.x>=b.lo.x && lo.y<=b.hi.y && hi.y>=b.lo.y;
    }
    bool behind(Vec p,Vec heading)const {
        const Vec extreme={heading.x<0?lo.x:hi.x,heading.y<0?lo.y:hi.y};
        return dot(extreme-p,heading)<-eps;
    }
};
Box bounds(Vec a,Vec b){Box box;box.add(a);box.add(b);return box;}

// Median-split kd tree. Queries see an immutable frame.
struct Node {Box box; int begin,end,left=-1,right=-1;};
struct SpatialTree {
    std::vector<Node> nodes;
    std::vector<int> order;
    template<class Boxes>
    int build_node(int b,int e,const Boxes& boxes){
        Box extent;
        for(int k=b;k<e;++k)extent.add(boxes[order[k]]);
        const int id=int(nodes.size());
        nodes.push_back({extent,b,e});
        if(e-b<=6)return id;
        const bool x=(extent.hi.x-extent.lo.x>=extent.hi.y-extent.lo.y);
        const int m=(b+e)/2;
        std::nth_element(order.begin()+b,order.begin()+m,order.begin()+e,[&](int l,int r){
            const Box& a=boxes[l];const Box& c=boxes[r];
            return x?a.lo.x+a.hi.x<c.lo.x+c.hi.x:a.lo.y+a.hi.y<c.lo.y+c.hi.y;
        });
        const int left=build_node(b,m,boxes),right=build_node(m,e,boxes);
        nodes[id].left=left;nodes[id].right=right;return id;
    }
    void build(const std::vector<Box>& boxes){
        nodes.clear();order.resize(boxes.size());std::iota(order.begin(),order.end(),0);
        if(!order.empty())build_node(0,int(order.size()),boxes);
    }
};
SpatialTree people;
unsigned long long frame_generation=0;
struct Walls {
    SpatialTree tree;
    std::vector<Box> boxes;
    std::vector<Edge> snapshot;
    const World* owner=nullptr;
    unsigned long long checked=0;
    void prepare(const World& w){
        if(owner==&w && checked==frame_generation)return;
        const auto same=[](const Edge& a,const Edge& b){
            return a.obj==b.obj && a.a.x==b.a.x && a.a.y==b.a.y && a.b.x==b.b.x && a.b.y==b.b.y;
        };
        if(owner!=&w || snapshot.size()!=w.edges.size() || !std::equal(snapshot.begin(),snapshot.end(),w.edges.begin(),same)){
            snapshot=w.edges;boxes.clear();boxes.reserve(snapshot.size());
            for(const Edge& e:snapshot)boxes.push_back(bounds(e.a,e.b));
            tree.build(boxes);
        }
        owner=&w;checked=frame_generation;
    }
    bool occluded_node(int id,Vec p,Vec ray,const Box& line)const {
        const Node& node=tree.nodes[id];
        if(!node.box.intersects(line))return false;
        if(node.left>=0)return occluded_node(node.left,p,ray,line)||occluded_node(node.right,p,ray,line);
        for(int k=node.begin;k<node.end;++k){
            int j=tree.order[k];if(!boxes[j].intersects(line))continue;
            const Edge& e=snapshot[j];Vec d=e.b-e.a,a=e.a-p;
            const double den=cross(ray,d);
            if(std::abs(den)<=eps)continue;
            const double t=cross(a,d)/den,u=cross(a,ray)/den;
            if(t>eps && t<1-eps && u>=-eps && u<=1+eps)return true;
        }
        return false;
    }
    bool visible(Vec p,Vec q)const {
        return tree.nodes.empty() || !occluded_node(0,p,q-p,bounds(p,q));
    }
    template<class F> void visit(int id,const Box& query,F& action)const {
        const Node& node=tree.nodes[id];if(!node.box.intersects(query))return;
        if(node.left>=0){visit(node.left,query,action);visit(node.right,query,action);return;}
        for(int k=node.begin;k<node.end;++k){
            int j=tree.order[k];if(boxes[j].intersects(query))action(snapshot[j]);
        }
    }
    template<class F> void visit(const Box& query,F action)const {
        if(!tree.nodes.empty())visit(0,query,action);
    }
};
thread_local Walls walls;
// Radial representation of the complete line-of-sight polygon. For each open
// interval between vertex directions, its boundary lies on one original edge.
struct VisibilitySector { double start; int boundary; };
struct SightRegion {
    std::vector<VisibilitySector> sectors;
    bool on_boundary=false;
    void build(const World& w,Vec p){
        struct Event {double angle;int edge;bool starts;};
        thread_local std::vector<Event> events;
        thread_local std::vector<int> active;
        events.clear();active.clear();sectors.clear();on_boundary=false;
        for(int i=0;i<int(w.edges.size());++i){
            const auto& e=w.edges[i];
            Vec a=e.a-p,b=e.b-p;
            const double area=cross(a,b);
            if(std::abs(area)<1e-9 && dot(a,b)<=1e-9){on_boundary=true;return;}
            if(area==0)continue;
            double first=std::atan2(a.y,a.x),last=std::atan2(b.y,b.x);
            if(area<0)std::swap(first,last);
            if(first==last)continue;
            events.push_back({first,i,true});events.push_back({last,i,false});
            if(first>last)active.push_back(i);
        }
        std::sort(events.begin(),events.end(),[](const auto& a,const auto& b){return a.angle<b.angle;});
        for(size_t i=0;i<events.size();){
            const double angle=events[i].angle;
            while(i<events.size() && events[i].angle==angle){
                const auto& event=events[i++];
                if(event.starts)active.push_back(event.edge);
                else {
                    auto it=std::find(active.begin(),active.end(),event.edge);
                    if(it!=active.end()){*it=active.back();active.pop_back();}
                }
            }
            const double next=i==events.size()?events.front().angle+2*pi:events[i].angle;
            const double mid=(angle+next)*.5;const Vec ray{std::cos(mid),std::sin(mid)};
            double best=inf;int boundary=-1;
            for(int j:active){
                const auto& e=w.edges[j];Vec d=e.b-e.a;
                const double den=cross(ray,d);
                if(!den)continue;
                const double distance=cross(e.a-p,d)/den;
                if(distance>=0 && distance<best){best=distance;boundary=j;}
            }
            sectors.push_back({angle,boundary});
        }
    }
    bool contains(const World& w,Vec p,Vec q)const{
        auto fallback=[&](){return walls.visible(p,q);};
        if(on_boundary || sectors.empty())return fallback();
        Vec ray=q-p;double angle=std::atan2(ray.y,ray.x);
        auto right=std::upper_bound(sectors.begin(),sectors.end(),angle,
            [](double a,const VisibilitySector& s){return a<s.start;});
        const auto& r=right==sectors.end()?sectors.front():*right;
        const auto& l=right==sectors.begin()?sectors.back():*(right-1);
        const double dl=std::abs(std::remainder(angle-l.start,2*pi)),dr=std::abs(std::remainder(r.start-angle,2*pi));
        if(std::min(dl,dr)<1e-7 || l.boundary<0)return fallback();
        const auto& e=w.edges[l.boundary];
        const Vec d=e.b-e.a,a=e.a-p;const double den=cross(ray,d);
        if(std::abs(den)<=eps)return fallback();
        const double t=cross(a,d)/den,u=cross(a,ray)/den;
        if(t<=eps || u<0 || u>1)return fallback();
        return t>=1-eps;
    }
};
std::vector<SightRegion> frame_regions;
const World* region_world=nullptr;
bool point_visible(int i,Vec p,Vec q){
    return frame_regions[i].contains(*region_world,p,q);
}

Vec heading(const Agent& a){
    if(norm2(a.dir)>eps*eps)return a.dir;
    return norm2(a.v)>eps*eps?a.v:unit(a.goal-a.p);
}
using Ranked=std::pair<double,int>;
struct NeighborSearch {
    const std::vector<Agent>& agents;
    int me;
    Vec p,d;
    std::array<Ranked,10> top{};
    int size=0;
    std::vector<int> contacts;
    double limit()const{return size<10?inf:top.back().first+eps;}
    void visit(int id){
        const Node& node=people.nodes[id];
        const double closest=node.box.dist2(p);
        if(closest>diameter*diameter+eps && (closest>limit() || node.box.behind(p,d)))return;
        if(node.left>=0){
            int l=node.left,r=node.right;
            if(people.nodes[r].box.dist2(p)<people.nodes[l].box.dist2(p))std::swap(l,r);
            visit(l);visit(r);return;
        }
        for(int k=node.begin;k<node.end;++k){
            int j=people.order[k];if(j==me)continue;
            Vec q=agents[j].p;
            double ds=norm2(q-p);
            if(ds<=diameter*diameter+eps)contacts.push_back(j);
            Ranked candidate{ds,j};
            if((size==10 && candidate>=top.back()) || dot(q-p,d)<-eps || !point_visible(me,p,q))continue;
            if(size<10)++size;
            int at=size-1;
            while(at>0 && candidate<top[at-1]){top[at]=top[at-1];--at;}
            top[at]=candidate;
        }
    }
};

// Keep the range of parameters where the scalar, linear in t, is >= 0.
bool halfspace(double start,double end,double& low,double& high){
    if(start>=0 && end>=0)return true;
    if(start<0 && end<0)return false;
    const double x=start/(start-end);
    if(start<0)low=std::max(low,x);else high=std::min(high,x);
    return low<high-eps;
}
bool disk_clip(Vec p,const Edge& edge,Edge& out){
    Vec e=edge.b-edge.a;
    const double l2=norm2(e);
    if(l2<eps*eps || cross(e,p-edge.a)>eps)return false;
    const double projection=dot(p-edge.a,e)/l2;
    const double side=cross(e,p-edge.a);
    const double span2=(sight*sight-side*side/l2)/l2;
    if(span2<=0)return false;
    double span=std::sqrt(span2),a=std::max(0.0,projection-span),b=std::min(1.0,projection+span);
    if(b-a<=eps)return false;
    out={edge.a+e*a,edge.a+e*b,edge.obj};return true;
}
// For a front-facing blocker cd, a point is hidden if its direction lies
// between pc and pd and it is farther than the support line of cd.
bool shadow(Vec p,const Edge& blocker,const Edge& target,double& start,double& end){
    const Vec c=blocker.a-p,d=blocker.b-p,e=blocker.b-blocker.a;
    const Vec a=target.a-p,b=target.b-p;
    if(cross(c,d)>=-eps)return false;
    start=0;end=1;
    return halfspace(cross(e,target.a-blocker.a)-eps,cross(e,target.b-blocker.a)-eps,start,end)
        && halfspace(-cross(c,a),-cross(c,b),start,end)
        && halfspace(cross(d,a),cross(d,b),start,end);
}
void visible_walls(Vec p,std::vector<Edge>& result){
    thread_local std::vector<Edge> close;
    thread_local std::vector<std::pair<double,double>> covered;
    close.clear();const Vec span{sight,sight};
    walls.visit(bounds(p-span,p+span),[&](const Edge& e){
        Edge cut;if(disk_clip(p,e,cut))close.push_back(cut);
    });
    result.reserve(close.size());
    for(size_t j=0;j<close.size();++j){
        const Edge& e=close[j];Vec ray=e.b-e.a;
        covered.clear();
        bool completely_hidden=false;
        for(size_t k=0;k<close.size();++k)if(k!=j){
            double lo,hi;
            if(shadow(p,close[k],e,lo,hi)){
                if(lo<=eps && hi>=1-eps){completely_hidden=true;break;}
                covered.emplace_back(lo,hi);
            }
        }
        if(completely_hidden)continue;
        if(covered.empty()){result.push_back(e);continue;}
        std::sort(covered.begin(),covered.end());
        double from=0;
        for(auto run:covered){
            if(run.first>from+eps)result.push_back({e.a+ray*from,e.a+ray*run.first,e.obj});
            from=std::max(from,run.second);
        }
        if(from<1-eps)result.push_back({e.a+ray*from,e.b,e.obj});
    }
}
int density_count(int id,const std::vector<Agent>& agents,int i,Vec d){
    Vec p=agents[i].p;const Node& node=people.nodes[id];
    if(node.box.dist2(p)>stream_range*stream_range || node.box.behind(p,d))return 0;
    if(node.left>=0)return density_count(node.left,agents,i,d)+density_count(node.right,agents,i,d);
    int count=0;
    for(int k=node.begin;k<node.end;++k){
        int j=people.order[k];if(i==j)continue;
        Vec q=agents[j].p;
        if(norm2(q-p)<=stream_range*stream_range && dot(q-p,d)>=-eps && point_visible(i,p,q))++count;
    }
    return count;
}
}

void index_agents(const std::vector<Agent>& agents){
    ++frame_generation;
    static std::vector<Box> positions;
    positions.clear();positions.reserve(agents.size());
    for(const Agent& a:agents)positions.push_back(bounds(a.p,a.p));
    people.build(positions);
}
Nearby perceive(const World& w,const std::vector<Agent>& agents,int i){
    walls.prepare(w);
    const auto& a=agents[i];NeighborSearch query{agents,i,a.p,heading(a),{},0,{}};
    if(!people.nodes.empty())query.visit(0);
    Nearby result;result.world=&w;
    result.agents.reserve(query.contacts.size()+query.size);
    for(int j=0;j<query.size;++j)result.agents.push_back(query.top[j].second);
    for(int j:query.contacts)
        if(std::find(result.agents.begin(),result.agents.end(),j)==result.agents.end())result.agents.push_back(j);
    visible_walls(a.p,result.edges);return result;
}
Vec streams(const std::vector<Agent>& agents,int i,const Nearby& n,Vec preferred){
    if(n.agents.empty() || norm2(preferred)<eps*eps)return preferred;
    const Agent& a=agents[i];const Vec d=heading(a);
    const Vec alignment=norm2(a.v)>eps*eps?a.v:preferred;
    std::array<int,5> selected;
    int used=0;
    // Perceive supplies visible neighbors in increasing distance before
    // appending additional contacts. Back-facing or occluded contacts do not vote.
    if(n.world)walls.prepare(*n.world);
    for(int j:n.agents){
        Vec displacement=agents[j].p-a.p;
        if(dot(displacement,d)<-eps || norm2(displacement)>stream_range*stream_range ||
           (n.world && !point_visible(i,a.p,agents[j].p)))continue;
        selected[used++]=j;if(used==5)break;
    }
    if(!used)return preferred;
    int count=used;
    if(n.world && !people.nodes.empty())count=density_count(0,agents,i,d);

    // Estimate visible sector area by midpoint quadrature, clipping rays against static boundary segments.
    constexpr int rays=32;
    static const auto bases=[](){
        std::array<Vec,rays> r{};
        for(int k=0;k<rays;++k){ const double t=pi*((k+.5)/rays-.5); r[k]={std::cos(t),std::sin(t)}; }
        return r;
    }();
    double visible_fraction=1;
    if(n.world && norm2(d)>eps){
        std::array<double,rays> reach;reach.fill(stream_range);
        const Vec forward=unit(d), side{-forward.y,forward.x};
        const Vec span{stream_range,stream_range};
        walls.visit(bounds(a.p-span,a.p+span),[&](const Edge& wall){
            const Vec edge=wall.b-wall.a,offset=wall.a-a.p;
            for(int k=0;k<rays;++k){
                const Vec ray=forward*bases[k].x+side*bases[k].y;
                const double det=cross(ray,edge);
                if(std::abs(det)<eps)continue;
                const double depth=cross(offset,edge)/det;
                const double along=cross(offset,ray)/det;
                if(depth>=0 && depth<reach[k] && along>=0 && along<=1)reach[k]=depth;
            }
        });
        double sum=0;for(double length:reach)sum+=length*length;
        visible_fraction=std::max(1e-8,sum/(rays*stream_range*stream_range));
    }
    const double rho=std::min(1.0,6.0*radius*radius*count/(stream_range*stream_range*visible_fraction));

    Vec total{};double speed_sum=0;int contributing=0;
    for(int k=0;k<used;++k){
        const Agent& b=agents[selected[k]];
        if(dot(alignment,b.v)<=0)continue;
        Vec relative=b.p-a.p;const double distance=norm(relative),s=norm(b.v);
        const double f=rho*distance/stream_range;
        total=total+(distance>eps?rotate(b.v,f*signed_angle(b.v,relative)):b.v);
        speed_sum+=s;++contributing;
    }
    if(!contributing || norm2(total)<eps*eps)return preferred;
    const double turn=signed_angle(total,preferred),deviation=std::abs(turn);
    const double threshold=pi/4;
    const double phi=std::clamp((deviation-threshold)/threshold,0.0,1.0);
    const double density_term=1-rho;
    const double incentive=std::max(phi,density_term*density_term*density_term);
    const double speed=speed_sum/contributing*(1-incentive)+norm(preferred)*incentive;
    return rotate(unit(total),incentive*turn)*speed;
}

namespace {
// Collision time of two disks under a constant relative velocity. delta is
// other center minus own center, gap is their squared distance less R^2.
double disk_time(Vec delta,double gap,Vec relative_velocity,double speed2){
    if(gap<=eps)return 0;
    const double approach=dot(delta,relative_velocity);
    if(approach<=0 || speed2<=eps*eps)return inf;
    const double discriminant=approach*approach-speed2*gap;
    if(discriminant<0)return inf;
    return gap/(approach+std::sqrt(discriminant));
}
struct Capsule {
    Vec a,b,tangent,normal;
    double length,along,side,gap_a,gap_b;
    bool touching;
    Capsule(Vec p,const Edge& e){
        a=e.a-p;b=e.b-p;
        Vec span=b-a;length=norm(span);
        tangent=length>eps?span/length:Vec{};normal={-tangent.y,tangent.x};
        along=-dot(a,tangent);side=-dot(a,normal);
        gap_a=norm2(a)-radius*radius;gap_b=norm2(b)-radius*radius;
        touching=(along>=0 && along<=length && length>eps)?std::abs(side)<=radius+eps:std::min(gap_a,gap_b)<=eps;
    }
    double hit(Vec v,double speed2)const {
        if(touching)return 0;
        const double vn=dot(v,normal);
        if((side>radius && vn<-eps) || (side < -radius && vn>eps)){
            const double t=(std::copysign(radius,side)-side)/vn;
            const double u=along+t*dot(v,tangent);
            // Entry into the infinite strip is a lower bound on contact.
            if(u>=0 && u<=length)return t;
        }
        return std::min(disk_time(a,gap_a,v,speed2),disk_time(b,gap_b,v,speed2));
    }
};
signed char side_decision(double x){return x>eps?-1:x < -eps?1:0;}
signed char obstacle_decision(Vec p,Vec step,const Edge& e){
    Vec d=e.b-e.a,from=p-e.a;
    double side0=cross(d,from),side1=side0+cross(d,step);
    if(side0>eps)return 0;
    double u0=dot(from,d),du=dot(step,d),u1=u0+du,extent=norm2(d);
    if(extent<=eps*eps)return 0;
    if(side1<=eps && ((u0<0 && u1<0) || (u0>extent && u1>extent)))return 0;
    if(side1>eps){
        double u=u0+du*std::clamp(-side0/(side1-side0),0.0,1.0);
        if(u < -eps || u>extent+eps)return u<extent*.5?1:-1;
    }
    return side_decision(du);
}
signed char agent_decision(Vec p,Vec step,const Agent& neighbor,double tau){
    Vec a=neighbor.p-p,travel=neighbor.v*tau;
    const double length2=norm2(step),x0=dot(a,step),dx=dot(travel,step),x1=x0+dx;
    if(x0 < -eps || x1>length2+eps)return 0;
    double det=cross(step,travel);
    if(std::abs(det)>eps){
        // The two segment parameters are independent. Synchronize the
        // neighbor at the time *we* would reach the geometric intersection.
        const double own=cross(a,travel)/det,other=cross(a,step)/det;
        if(own>=-eps && own<=1+eps && other>=-eps && other<=1+eps)
            return side_decision(cross(step,a+travel*std::clamp(own,0.0,1.0)));
    }
    double lo=0,hi=1;
    if(std::abs(dx)<eps){
        if(x0 < -eps || x0>length2+eps)return 0;
    }else {
        double t0=-x0/dx,t1=(length2-x0)/dx;
        if(t0>t1)std::swap(t0,t1);
        lo=std::max(0.0,t0);hi=std::min(1.0,t1);
        if(lo>hi+eps)return 0;
    }
    return side_decision(cross(step,a+travel*((lo+hi)*.5)));
}
struct DiscNeighbor {Vec relative,velocity;double gap;};
struct Sample {double cosine,sine,offset;};
const std::array<Sample,15>& angles(){
    static const std::array<Sample,15> result=[]{
        std::array<Sample,15> s{};
        for(int j=0;j<15;++j){
            const int delta=(j%2?1:-1)*((j+1)/2);
            const double angle=pi*delta/14;
            s[j]={std::cos(angle),std::sin(angle),std::abs(angle)};
        }
        return s;
    }();
    return result;
}
}

double horizon(const Agent& a,const Nearby& n,Vec preferred,Vec attractor){
    if(a.speed<=eps)return 0;
    double tau=norm(attractor-a.p)/a.speed;
    const double speed2=norm2(preferred);
    if(tau<=eps || speed2<eps*eps)return tau;
    auto inspect=[&](const Edge& e){tau=std::min(tau,Capsule(a.p,e).hit(preferred,speed2));};
    if(n.world){
        walls.prepare(*n.world);
        Box path=bounds(a.p,a.p+preferred*tau);const Vec margin{radius,radius};
        path.lo=path.lo-margin;path.hi=path.hi+margin;walls.visit(path,inspect);
    }else {
        for(const Edge& e:n.edges)inspect(e);
    }
    return tau;
}
Strategy velocity_strategy(const World& w,const std::vector<Agent>& agents,int i,const Nearby& n,Vec v,double tau,bool include_agents){
    Strategy decisions(w.rings.size()+(include_agents?agents.size():0),0);
    Vec step=v*tau,p=agents[i].p;
    if(tau<=0 || norm2(step)<eps*eps)return decisions;
    for(const Edge& e:n.edges){
        signed char value=obstacle_decision(p,step,e);
        if(!value)continue;
        auto& current=decisions[e.obj];
        if(!current)current=value;
        else if(current!=value)current=2;
    }
    for(size_t j=0;j<w.rings.size();++j)if(decisions[j]==2)decisions[j]=0;
    if(include_agents)for(int j:n.agents)
        decisions[w.rings.size()+j]=agent_decision(p,step,agents[j],tau);
    return decisions;
}
LocalPlan avoid(const World& w,const std::vector<Agent>& agents,int i,const Nearby& n,Vec adjusted,double tau,const Strategy* target){
    const Agent& a=agents[i];
    Vec center=unit(adjusted);
    if(norm2(center)<eps)center=unit(heading(a));
    if(norm2(center)<eps)center={1,0};
    if(a.speed<=eps)return {Vec{},target?velocity_strategy(w,agents,i,n,{},tau,true):Strategy{},true};
    thread_local std::vector<Capsule> obstacles;
    thread_local std::vector<DiscNeighbor> discs;
    obstacles.clear();discs.clear();
    bool touching=false;
    for(const Edge& e:n.edges){
        obstacles.emplace_back(a.p,e);touching|=obstacles.back().touching;
    }
    for(int j:n.agents){
        Vec d=agents[j].p-a.p;
        double gap=norm2(d)-diameter*diameter;touching|=gap<=eps;
        discs.push_back({d,agents[j].v,gap});
    }
    auto raw_angle=[](Vec u,Vec v){
        return angle(Vector2D(float(u.x),float(u.y)),Vector2D(float(v.x),float(v.y)));
    };
    const double adjusted_speed=norm(adjusted);
    const double input_speed=adjusted_speed>eps && std::abs(adjusted_speed-a.speed)>1e-9
        ? adjusted_speed : a.speed;
    double best=inf; LocalPlan winner{{},{},false};
    Vector2D axis(float(adjusted.x),float(adjusted.y));
    axis.normalize();
    const float half_angle=float(180.0/360.0*3.1415926535897);
    const float delta=(half_angle+half_angle)/14;
    for (double fraction:{.5,1.0}) {
        float theta=-half_angle;
        for(int ai=0; ai<15; ++ai,theta+=delta) {
            const Vector2D rotated=rotateCounterClockwise(axis,theta);
            const float magnitude=float(input_speed)*float(fraction);
            const Vec velocity{rotated.x()*magnitude,rotated.y()*magnitude};
            const double speed=norm(velocity);
            const Vec ray=unit(velocity);
            double wall_distance=sight;
            bool wall_known=false;
            const double lower=raw_angle(velocity,adjusted)+raw_angle(velocity,a.v)+(input_speed==a.speed ? std::abs(fraction-1) : std::abs(speed-input_speed)/input_speed);
            if(!std::isfinite(lower) || lower>=best-eps)continue;
            double distance=touching?0.0:sight;
            if(!touching){
                if(!wall_known){
                    for(const Capsule& obstacle:obstacles)
                        wall_distance=std::min(wall_distance,obstacle.hit(ray,1.0));
                    wall_known=true;
                }
                distance=wall_distance;
                // Each nearer contact increases the objective. Once this
                // candidate loses it cannot be rescued by another neighbor.
                if(lower+sight-distance>=best-eps)continue;
                for(const DiscNeighbor& b:discs){
                    Vec rel=velocity-b.velocity;
                    distance=std::min(distance,speed*disk_time(b.relative,b.gap,rel,norm2(rel)));
                    if(lower+sight-distance>=best-eps)break;
                }
            }
            const double cost=lower+sight-distance;
            if(cost>=best-eps)continue;
            Strategy decision;
            if(target){
                decision=velocity_strategy(w,agents,i,n,velocity,tau,true);
                if(!consistent(decision,*target))continue;
            }
            best=cost;winner={velocity,std::move(decision),true};
        }
    }
    // Zero speed is compatible with every target. found=false explicitly
    // identifies this fallback as outside the stipulated 30 samples.
    if(!winner.found)winner.s=velocity_strategy(w,agents,i,n,{},tau,true);
    return winner;
}
Vec contact(const std::vector<Agent>& agents,int i,const Nearby& n){
    constexpr double stiffness=5000;
    const Agent& a=agents[i];Vec force{};
    for(int j:n.agents){
        Vec away=a.p-agents[j].p;double d2=norm2(away);
        if(d2>=diameter*diameter)continue;
        double dist=std::sqrt(d2);
        Vec normal=dist>eps?away/dist:Vec{i<j?-1.0:1.0,0.0};
        force=force+normal*(stiffness*(diameter-dist));
    }
    // A vertex may belong to two visible edge pieces of the same wall.
    // Apply its normal spring once per object, using the nearest feature.
    struct WallContact{int obj;double penetration;Vec normal;};
    thread_local std::vector<WallContact> current;
    current.clear();
    for(const Edge& e:n.edges){
        Vec away=a.p-nearest(a.p,e.a,e.b);double d2=norm2(away);
        if(d2>=radius*radius)continue;
        double dist=std::sqrt(d2),penetration=radius-dist;
        auto it=std::find_if(current.begin(),current.end(),[&](const WallContact& c){return c.obj==e.obj;});
        if(it!=current.end() && it->penetration>=penetration)continue;
        Vec tangent=e.b-e.a;
        Vec normal=dist>eps?away/dist:unit(Vec{tangent.y,-tangent.x});
        WallContact hit{e.obj,penetration,normal};
        if(it!=current.end())*it=hit;else current.push_back(hit);
    }
    for(auto c:current)force=force+c.normal*(stiffness*c.penetration);
    return force;
}

void resize_visibility(const World& w,int n){region_world=&w;frame_regions.resize(n);}
void compute_visibility(const World& w,const std::vector<Agent>& agents,int i){
    walls.prepare(w);frame_regions[i].build(w,agents[i].p);
}
