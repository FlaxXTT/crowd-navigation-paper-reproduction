#include "model.hpp"
#include <boost/polygon/polygon.hpp>
#include <boost/polygon/voronoi.hpp>
#include <limits>
#include <map>
#include <queue>
#include <utility>

namespace {
namespace bp = boost::polygon;
using IPoint = bp::point_data<int>;
using ISegment = bp::segment_data<int>;
using IPoly = bp::polygon_data<int>;
using VDiagram = bp::voronoi_diagram<double>;
constexpr double scale = 1e6, clearance = .5, eps = 3e-7;
constexpr double infinity = std::numeric_limits<double>::infinity();
constexpr double pi = 3.14159265358979323846;
IPoint integer(Vec p) { return {int(std::llround(p.x*scale)),int(std::llround(p.y*scale))}; }
Vec real(IPoint p) { return {p.x()/scale,p.y()/scale}; }
Vec mix(Vec a, Vec b, double t) { return a+(b-a)*t; }
Vec project(Vec p, Vec a, Vec b) {
    Vec d=b-a;
    return a+d*std::clamp(dot(p-a,d)/std::max(norm2(d),1e-24),0.,1.);
}
double orient(Vec a, Vec b, Vec p) { return cross(b-a,p-a); }
bool same(Vec a, Vec b) { return norm2(a-b)<1e-15; }
bool inside(const std::vector<Vec>& ring, Vec p) {
    bool yes=false;
    for (size_t i=0,j=ring.size()-1;i<ring.size();j=i++) {
        Vec a=ring[i],b=ring[j];
        if ((a.y>p.y)!=(b.y>p.y) && p.x<(b.x-a.x)*(p.y-a.y)/(b.y-a.y)+a.x) yes=!yes;
    }
    return yes;
}
bool free_point(const World& w,Vec p) {
    if (w.rings.empty() || !inside(w.rings.front(),p)) return false;
    for (size_t i=1;i<w.rings.size();++i) if (inside(w.rings[i],p)) return false;
    return true;
}

struct Portal { Vec left,right; };
struct Cell {
    std::vector<Vec> poly;
    Vec mid{};
    double x0=infinity,x1=-infinity,y0=infinity,y1=-infinity;
    std::vector<int> neighbors;
    std::vector<Portal> doors;
};
struct Cut {Vec a,b; int oa,ob;};
struct Arc { int to; double length; std::vector<int> cells, cuts; };
struct Node {Vec p; int cell=-1; double radius=0; std::vector<Arc> arcs;};
struct Planner {
    std::vector<Cell> cells;
    std::vector<Node> axis, fallback;
    std::vector<Cut> cuts;
    std::vector<int> face_next,face_prev;
    const World* world=nullptr;
} m;

std::vector<Vec> hull(std::vector<Vec> points) {
    std::sort(points.begin(),points.end(),[](Vec a,Vec b){return a.x==b.x?a.y<b.y:a.x<b.x;});
    std::vector<Vec> h(2*points.size());
    int k=0;
    for (Vec p:points) {
        while (k>=2 && orient(h[k-2],h[k-1],p)<=1e-13) --k;
        h[k++]=p;
    }
    int start=k+1;
    for (int i=int(points.size())-2;i>=0;--i) {
        Vec p=points[i];
        while (k>=start && orient(h[k-2],h[k-1],p)<=1e-13) --k;
        h[k++]=p;
    }
    h.resize(k-1);
    return h;
}
IPoly polygon(const std::vector<Vec>& ring) {
    std::vector<IPoint> q;
    for (Vec p:ring) q.push_back(integer(p));
    return IPoly(q.begin(),q.end());
}
void mesh(const World& w) {
    using namespace bp::operators;
    bp::polygon_set_data<int> space, walls;
    for (size_t i=0;i<w.rings.size();++i) space.insert(polygon(w.rings[i]),i!=0);
    // Cardinal supporting lines stay at radius r. The tiny slack preserves a
    // positive integer width for analytically admissible exactly-1 m gaps.
    constexpr int sides=32;
    const double r=(clearance-4e-6)/std::cos(pi/sides);
    std::vector<Vec> offsets;
    for (int i=0;i<sides;++i) {
        double a=(2*i+1)*pi/sides;
        offsets.push_back({r*std::cos(a),r*std::sin(a)});
    }
    for (const Edge& e:w.edges) {
        std::vector<Vec> ends;
        for (Vec v:offsets) { ends.push_back(e.a+v); ends.push_back(e.b+v); }
        walls.insert(polygon(hull(ends)));
    }
    space-=walls;
    std::vector<IPoly> traps;
    space.get_trapezoids(traps);
    struct Side {int cell;double y0,y1;bool right;};
    std::map<int,std::vector<Side>> sides_at_x;
    for (const auto& trap:traps) {
        Cell c;
        for (auto it=trap.begin();it!=trap.end();++it) {
            Vec p=real(*it);
            if (c.poly.empty() || !same(c.poly.back(),p)) c.poly.push_back(p);
        }
        if (c.poly.size()>1 && same(c.poly.front(),c.poly.back())) c.poly.pop_back();
        if (c.poly.size()<3) continue;
        double area=0.;
        for (size_t i=0;i<c.poly.size();++i) area+=cross(c.poly[i],c.poly[(i+1)%c.poly.size()]);
        if (area<0) std::reverse(c.poly.begin(),c.poly.end());
        for (Vec p:c.poly) {
            c.mid=c.mid+p; c.x0=std::min(c.x0,p.x); c.x1=std::max(c.x1,p.x);
            c.y0=std::min(c.y0,p.y); c.y1=std::max(c.y1,p.y);
        }
        c.mid=c.mid/double(c.poly.size());
        int id=int(m.cells.size());
        for (int dir=0;dir<2;++dir) {
            double x=dir?c.x1:c.x0, lo=infinity, hi=-infinity;
            for (Vec p:c.poly) if (std::abs(x-p.x)<eps) {lo=std::min(lo,p.y);hi=std::max(hi,p.y);}
            if (hi-lo>eps) sides_at_x[int(std::lround(x*scale))].push_back({id,lo,hi,dir==1});
        }
        m.cells.push_back(std::move(c));
    }
    for (const auto& col:sides_at_x) for (const Side& left:col.second) if (left.right)
        for (const Side& right:col.second) if (!right.right) {
            double y0=std::max(left.y0,right.y0),y1=std::min(left.y1,right.y1);
            if (y1-y0<=eps) continue;
            double x=col.first/scale;
            Cell &a=m.cells[left.cell], &b=m.cells[right.cell];
            a.neighbors.push_back(right.cell);a.doors.push_back({{x,y1},{x,y0}});
            b.neighbors.push_back(left.cell);b.doors.push_back({{x,y0},{x,y1}});
        }
}
bool contains(const Cell& c,Vec p) {
    if (p.x<c.x0-eps || p.x>c.x1+eps || p.y<c.y0-eps || p.y>c.y1+eps) return false;
    for (size_t i=0;i<c.poly.size();++i) {
        Vec a=c.poly[i],b=c.poly[(i+1)%c.poly.size()];
        if (orient(a,b,p)<-eps*norm(b-a)) return false;
    }
    return true;
}
int locate(Vec p) {
    for (int i=0;i<int(m.cells.size());++i) if (contains(m.cells[i],p)) return i;
    return -1;
}
bool crosses_door(Vec a,Vec b,Portal d) {
    double x=d.left.x,lo=std::min(d.left.y,d.right.y),hi=std::max(d.left.y,d.right.y);
    if (x<std::min(a.x,b.x)-eps || x>std::max(a.x,b.x)+eps) return false;
    if (std::abs(a.x-b.x)<eps) return std::max(a.y,b.y)>=lo-eps && std::min(a.y,b.y)<=hi+eps;
    double y=a.y+(b.y-a.y)*(x-a.x)/(b.x-a.x);
    return y>=lo-eps && y<=hi+eps;
}
std::vector<int> trace(Vec a,int ca,Vec b,int cb) {
    if (ca<0 || cb<0) return {};
    if (ca==cb) return {ca};
    std::vector<int> prev(m.cells.size(),-1),q{ca};
    prev[ca]=ca;
    for (size_t k=0;k<q.size() && prev[cb]<0;++k) {
        int u=q[k];
        const auto& c=m.cells[u];
        for (size_t i=0;i<c.neighbors.size();++i) {
            int v=c.neighbors[i];
            if (prev[v]<0 && crosses_door(a,b,c.doors[i])) { prev[v]=u;q.push_back(v); }
        }
    }
    if (prev[cb]<0) return {};
    std::vector<int> path{cb};
    while (path.back()!=ca) path.push_back(prev[path.back()]);
    std::reverse(path.begin(),path.end());
    return path;
}

// Test the shadow of each physical boundary segment. All three shadow
// half-planes are affine in travel along the moving sight-line endpoint.
double first_hidden(const World& w,Vec eye,Vec a,Vec b) {
    double first=1;
    double x0=std::min({eye.x,a.x,b.x}),x1=std::max({eye.x,a.x,b.x});
    double y0=std::min({eye.y,a.y,b.y}),y1=std::max({eye.y,a.y,b.y});
    for (const auto& e:w.edges) {
        if (std::max(e.a.x,e.b.x)<x0 || std::min(e.a.x,e.b.x)>x1 ||
            std::max(e.a.y,e.b.y)<y0 || std::min(e.a.y,e.b.y)>y1) continue;
        Vec u=e.a-eye,v=e.b-eye,s=a-eye,d=b-a;
        double turn=cross(u,v);
        if (std::abs(turn)<1e-12) continue;
        if (turn<0) std::swap(u,v);
        double lo=0,hi=first;
        auto half=[&](double base,double slope){
            if (slope>1e-13) lo=std::max(lo,(-base)/slope);
            else if (slope< -1e-13) hi=std::min(hi,(-base)/slope);
            else if (base<=1e-12) hi=-1;
        };
        half(cross(u,s),cross(u,d));
        half(cross(s,v),cross(d,v));
        half(-cross(v-u,s-u),-cross(v-u,d));
        if (hi>lo+1e-11) first=std::max(0.,lo);
    }
    return first;
}
// Each physical segment gets a polygonal radius-.25 capsule. An external
// eye sees the shadow of the capsule boundary. The wall stays optically
// opaque when the eye already overlaps it, while contact recovery is allowed.
double disk_hidden(const World& world, Vec eye, Vec a, Vec b) {
    constexpr double radius=.25;
    constexpr int sides=32;
    const double corner_radius=radius/std::cos(pi/sides);
    struct Capsule {
        Edge physical;
        World outline;
        double x0,x1,y0,y1;
    };
    static std::vector<Capsule> capsules;
    static const World *source=nullptr;
    if (source!=&world) {
        source=&world;
        capsules.clear();
        for (const Edge& wall:world.edges) {
            Capsule cap{wall,{},std::min(wall.a.x,wall.b.x)-corner_radius,
                std::max(wall.a.x,wall.b.x)+corner_radius,std::min(wall.a.y,wall.b.y)-corner_radius,
                std::max(wall.a.y,wall.b.y)+corner_radius};
            std::vector<Vec> points;
            for(int i=0;i<sides;++i) {
                double theta=(2*i+1)*pi/sides;
                Vec delta{corner_radius*std::cos(theta),corner_radius*std::sin(theta)};
                points.push_back(wall.a+delta);
                points.push_back(wall.b+delta);
            }
            auto boundary=hull(points);
            for(size_t i=0;i<boundary.size();++i)
                cap.outline.edges.push_back({boundary[i],boundary[(i+1)%boundary.size()],wall.obj});
            capsules.push_back(std::move(cap));
        }
    }
    double first=first_hidden(world,eye,a,b);
    const double x0=std::min({eye.x,a.x,b.x}),x1=std::max({eye.x,a.x,b.x});
    const double y0=std::min({eye.y,a.y,b.y}),y1=std::max({eye.y,a.y,b.y});
    for(const Capsule& cap:capsules) {
        if(cap.x0>x1 || cap.x1<x0 || cap.y0>y1 || cap.y1<y0) continue;
        if(norm2(eye-project(eye,cap.physical.a,cap.physical.b))<=corner_radius*corner_radius) continue;
        first=std::min(first,first_hidden(cap.outline,eye,a,b));
        if(first==0) break;
    }
    return first;
}

struct Site { Vec a,b; int obj; };
Site site(const World& w,const VDiagram::cell_type& c) {
    const Edge& e=w.edges[c.source_index()];
    if (!c.contains_point()) return {e.a,e.b,e.obj};
    Vec p=c.source_category()==bp::SOURCE_CATEGORY_SEGMENT_START_POINT?e.a:e.b;
    return {p,p,e.obj};
}
struct Sample { Vec p,a,b;int oa=-1,ob=-1;double r=0;std::vector<int> adj; };
void medial(const World& w) {
    std::vector<ISegment> input;
    for (const Edge& e:w.edges) input.emplace_back(integer(e.a),integer(e.b));
    VDiagram vd;
    bp::construct_voronoi(input.begin(),input.end(),&vd);
    std::vector<Sample> sample;
    std::map<const VDiagram::vertex_type*,int> terminals;
    for (const auto& e:vd.edges()) {
        if (!e.is_finite() || !e.is_primary() || &e>e.twin()) continue;
        Site a=site(w,*e.cell()),b=site(w,*e.twin()->cell());
        Vec p{e.vertex0()->x()/scale,e.vertex0()->y()/scale};
        Vec q{e.vertex1()->x()/scale,e.vertex1()->y()/scale};
        if (norm2(p-q)<1e-16) continue;
        auto center=[&](double t){
            Vec guess=mix(p,q,t);
            if (e.is_linear()) return guess;
            Site point=same(a.a,a.b)?a:b, segment=same(a.a,a.b)?b:a;
            Vec along=unit(segment.b-segment.a), normal{-along.y,along.x};
            double h=dot(point.a-segment.a,normal);
            if (std::abs(h)<1e-12) return guess;
            double x=dot(guess-point.a,along);
            return point.a+along*x+normal*((x*x-h*h)/(2*h));
        };
        if (!free_point(w,center(.5))) continue;
        int n=std::max(1,int(std::ceil(norm(p-q)/.45)));
        std::vector<double> time;
        for (int i=0;i<=n;++i) time.push_back(double(i)/n);
        if (same(a.a,a.b) || same(b.a,b.b)) {
            Vec f=same(a.a,a.b)?a.a:b.a;
            Vec axis=unit(q-p);
            if (!e.is_linear()) {Site s=same(a.a,a.b)?b:a;axis=unit(s.b-s.a);}
            double den=dot(q-p,axis);
            if (std::abs(den)>1e-12) {
                double t=dot(f-p,axis)/den;
                if (t>1e-7 && t<1.-1e-7) time.push_back(t);
            }
            std::sort(time.begin(),time.end());
            time.erase(std::unique(time.begin(),time.end(),[](double x,double y){return std::abs(x-y)<1e-8;}),time.end());
        }
        int last=-1;
        for (double t:time) {
            Vec c=center(t);
            const auto* vert=t==0?e.vertex0():(t==1?e.vertex1():nullptr);
            int id;
            Vec u=project(c,a.a,a.b),v=project(c,b.a,b.b);
            if (vert && terminals.count(vert)) {
                id=terminals[vert];
                if (norm2(u-v)>norm2(sample[id].a-sample[id].b)) {
                    sample[id].a=u;sample[id].b=v;sample[id].oa=a.obj;sample[id].ob=b.obj;
                }
            } else {
                id=int(sample.size());
                sample.push_back({c,u,v,a.obj,b.obj,norm(c-u),{}});
                if (vert) terminals[vert]=id;
            }
            if (last>=0 && last!=id) {sample[id].adj.push_back(last);sample[last].adj.push_back(id);}
            last=id;
        }
    }
    // A midpoint of a flat minimum gives a single cut across a parallel-sided corridor.
    std::vector<bool> seen(sample.size());
    for (int i=0;i<int(sample.size());++i) if (!seen[i]) {
        std::vector<int> flat{i}; seen[i]=true;
        bool lower=false,higher=false;
        Vec sum{};
        for (size_t j=0;j<flat.size();++j) {
            int k=flat[j];sum=sum+sample[k].p;
            for (int v:sample[k].adj) {
                double dr=sample[v].r-sample[i].r;
                if (dr< -3e-6) lower=true;
                else if (dr>3e-6) higher=true;
                else if (!seen[v]) {seen[v]=true;flat.push_back(v);}
            }
        }
        if (lower || !higher || sample[i].r<2e-5) continue;
        Vec mean=sum/double(flat.size());
        int best=-1; double dist=infinity;
        for (int k:flat) {
            const auto& s=sample[k];
            if (norm(s.a-s.b)<2*s.r-1e-4) continue;
            if (norm2(s.p-mean)<dist) {dist=norm2(s.p-mean);best=k;}
        }
        if (best>=0) {const auto& s=sample[best];m.cuts.push_back({s.a,s.b,s.oa,s.ob});}
    }
    m.axis.resize(sample.size());
    for (size_t i=0;i<sample.size();++i) {
        m.axis[i].p=sample[i].p;m.axis[i].radius=sample[i].r;m.axis[i].cell=locate(sample[i].p);
    }
    for (int i=0;i<int(sample.size());++i) if (m.axis[i].cell>=0)
        for (int j:sample[i].adj) if (j>i && m.axis[j].cell>=0) {
            auto path=trace(m.axis[i].p,m.axis[i].cell,m.axis[j].p,m.axis[j].cell);
            if (path.empty()) continue;
            double d=norm(m.axis[i].p-m.axis[j].p);
            m.axis[i].arcs.push_back({j,d,path,{}});
            std::reverse(path.begin(),path.end());
            m.axis[j].arcs.push_back({i,d,std::move(path),{}});
        }
}
std::vector<int> crossings(Vec p,Vec q) {
    std::vector<std::pair<double,int>> hits;
    for (int i=0;i<int(m.cuts.size());++i) {
        const auto& c=m.cuts[i];
        Vec axis=c.b-c.a;
        double a=cross(axis,p-c.a),b=cross(axis,q-c.a);
        double tol=1e-8*norm(axis);
        if (std::abs(a)<tol) a=0;
        if (std::abs(b)<tol) b=0;
        if ((a>=0)==(b>=0)) continue;
        double t=a/(a-b),along=dot(mix(p,q,t)-c.a,axis);
        if (along>=-eps && along<=norm2(axis)+eps) hits.emplace_back(t,(b>a?1:-1)*(i+1));
    }
    std::sort(hits.begin(),hits.end());
    std::vector<int> out;
    for (auto h:hits) out.push_back(h.second);
    return out;
}
void append_cuts(std::vector<int>& dest,const std::vector<int>& cuts) {
    for (int k:cuts) {
        if (!dest.empty() && dest.back()==-k) dest.pop_back();
        else dest.push_back(k);
    }
}
void build_faces(const World& w) {
    using Key=std::pair<int,int>;
    std::map<Key,int> ids;
    std::vector<Vec> verts;
    std::vector<std::vector<int>> incident;
    std::vector<int> from,to;
    auto index=[&](Vec p){
        Key key{int(std::llround(p.x*1e5)),int(std::llround(p.y*1e5))};
        auto it=ids.find(key);
        if (it!=ids.end()) return it->second;
        int i=int(verts.size());ids[key]=i;verts.push_back(p);incident.emplace_back();return i;
    };
    auto edge=[&](Vec a,Vec b){
        int u=index(a),v=index(b),h=int(from.size());
        if (u==v) return;
        from.push_back(u);to.push_back(v);incident[u].push_back(h);
        from.push_back(v);to.push_back(u);incident[v].push_back(h+1);
    };
    for (const auto& c:m.cuts) edge(c.a,c.b);
    int n=int(from.size());
    for (const auto& e:w.edges) {
        std::vector<std::pair<double,Vec>> pts{{0,e.a},{norm2(e.b-e.a),e.b}};
        for (const auto& c:m.cuts) for (Vec p:{c.a,c.b})
            if (norm2(project(p,e.a,e.b)-p)<1e-10) pts.push_back({dot(p-e.a,e.b-e.a),p});
        std::sort(pts.begin(),pts.end(),[](auto a,auto b){return a.first<b.first;});
        for (size_t j=1;j<pts.size();++j) edge(pts[j-1].second,pts[j].second);
    }
    std::vector<int> next(from.size(),-1);
    for (size_t i=0;i<incident.size();++i) {
        auto& adj=incident[i];
        std::sort(adj.begin(),adj.end(),[&](int a,int b){
            Vec x=verts[to[a]]-verts[i],y=verts[to[b]]-verts[i];
            return std::atan2(x.y,x.x)<std::atan2(y.y,y.x);
        });
        for (size_t j=0;j<adj.size();++j) next[adj[j]^1]=adj[(j+adj.size()-1)%adj.size()];
    }
    m.face_next.assign(n,-1);m.face_prev.assign(n,-1);
    for (int i=0;i<n;++i) {
        int k=next[i];
        for (size_t guard=0;k>=n && guard<next.size();++guard) k=next[k];
        if (k>=0 && k<n) {m.face_next[i]=k;m.face_prev[k]=i;}
    }
}
Strategy strategy(int size,const std::vector<int>& seq) {
    Strategy s(size,0);
    std::vector<bool> touched(size);
    auto write=[&](int object,int decision) {
        if (!touched[object]) {s[object]=static_cast<signed char>(decision);touched[object]=true;}
        else if (s[object]!=decision) s[object]=0;
    };
    auto dart=[](int k){return 2*(std::abs(k)-1)+(k<0);};
    for (size_t i=0;i<seq.size();++i) {
        int k=seq[i];const auto& c=m.cuts[std::abs(k)-1];
        write(c.oa,k>0?-1:1);write(c.ob,k>0?1:-1);
        if (i+1==seq.size()) continue;
        int beg=dart(k),end=dart(seq[i+1])^1;
        for (int sign:{-1,1}) {
            const auto& next=sign<0?m.face_prev:m.face_next;
            int h=next[beg];std::vector<int> branch;
            while (h>=0 && h!=end && h!=beg && branch.size()<next.size()) {
                branch.push_back(h);h=next[h];
            }
            if (h==end) for (int face:branch) {
                const auto& side=m.cuts[face/2];write(side.oa,sign);write(side.ob,sign);
            }
        }
    }
    return s;
}
bool allowed(const std::vector<int>& hits,const Strategy& g,const Strategy& t) {
    auto val=[](const Strategy& s,int i){return i<int(s.size())?s[i]:0;};
    for (int k:hits) {
        const auto& c=m.cuts[std::abs(k)-1];
        int left=k>0?c.oa:c.ob,right=k>0?c.ob:c.oa;
        if (val(g,left)>0 || val(g,right)<0 || val(t,left)>0 || val(t,right)<0) return false;
    }
    return true;
}
void build_fallback_graph() {
    m.fallback.resize(m.cells.size());
    for (int i=0;i<int(m.cells.size());++i) {
        m.fallback[i].cell=i;m.fallback[i].p=m.cells[i].mid;
        for (size_t j=0;j<m.cells[i].neighbors.size();++j) {
            int v=m.cells[i].neighbors[j];auto d=m.cells[i].doors[j];Vec mid=(d.left+d.right)*.5;
            auto a=crossings(m.cells[i].mid,mid),b=crossings(mid,m.cells[v].mid);
            append_cuts(a,b);
            m.fallback[i].arcs.push_back({v,norm(m.cells[i].mid-mid)+norm(m.cells[v].mid-mid),{i,v},std::move(a)});
        }
    }
}
void append_cell(std::vector<int>& cells,int cell) {
    if (!cells.empty() && cells.back()==cell) return;
    if (cells.size()>=2 && cells[cells.size()-2]==cell) cells.pop_back();
    else cells.push_back(cell);
}
struct Entry {Vec p;int cell;};
bool recovery_clear(const World& w,Vec p,Vec q) {
    if (first_hidden(w,p,q,q)<1) return false;
    for (const Edge& e:w.edges) {
        Vec nearest=project(p,e.a,e.b);
        if (norm(p-nearest)<clearance-6e-6) {
            // Distance to a convex segment is convex along a ray. A
            // nonnegative initial derivative certifies monotone recovery.
            if (dot(p-nearest,q-p)<-1e-9) return false;
        } else {
            double d=std::min({norm(q-project(q,e.a,e.b)),norm(e.a-project(e.a,p,q)),
                               norm(e.b-project(e.b,p,q))});
            if (d<clearance-6e-6) return false;
        }
    }
    return true;
}
Entry enter(const World& w,Vec p) {
    int cell=locate(p);
    if (cell>=0) return {p,cell};
    Entry result{p,-1};
    if (!free_point(w,p)) return result;
    double best=infinity;
    for (int i=0;i<int(m.cells.size());++i) {
        const auto& c=m.cells[i];
        for (size_t k=0;k<c.poly.size();++k) {
            Vec q=project(p,c.poly[k],c.poly[(k+1)%c.poly.size()]);
            double dist=norm2(q-p);
            if (dist<best && recovery_clear(w,p,q)) {best=dist;result={q,i};}
        }
    }
    return result;
}
struct Link {int node=-1;std::vector<int> cells,cuts;};
Link attach(Entry e,const std::vector<Node>& graph,const Strategy& g,const Strategy& t,bool goal,bool fallback) {
    auto link=[&](int j, std::vector<int> cells) {
        std::vector<int> cuts=goal?crossings(graph[j].p,e.p):crossings(e.p,graph[j].p);
        return allowed(cuts,g,t)?Link{j,std::move(cells),std::move(cuts)}:Link{};
    };
    if (fallback) return link(e.cell,{e.cell});
    std::vector<std::pair<double,int>> nodes;
    nodes.reserve(graph.size());
    for (int j=0;j<int(graph.size());++j) if (graph[j].cell>=0 && !graph[j].arcs.empty())
        nodes.emplace_back(norm2(graph[j].p-e.p),j);
    size_t n=std::min<size_t>(nodes.size(),24);
    std::partial_sort(nodes.begin(),nodes.begin()+n,nodes.end());
    for (size_t i=0;i<n;++i) {
        int j=nodes[i].second;
        auto path=trace(e.p,e.cell,graph[j].p,graph[j].cell);
        if (path.empty()) continue;
        Link r=link(j,std::move(path));
        if (r.node>=0) return r;
    }
    return {};
}
struct Corridor {std::vector<int> cells,cuts;std::vector<Vec> spine;};
Corridor search(Entry start,Entry goal,const Strategy& g,const Strategy& t,bool fallback) {
    const auto& graph=fallback?m.fallback:m.axis;
    Link a=attach(start,graph,g,t,false,fallback),b=attach(goal,graph,g,t,true,fallback);
    if (a.node<0 || b.node<0) return {};
    using Item=std::pair<double,int>;
    std::priority_queue<Item,std::vector<Item>,std::greater<Item>> open;
    std::vector<double> dist(graph.size(),infinity);
    std::vector<int> parent(graph.size(),-1),arc(graph.size(),-1);
    dist[a.node]=0;open.push({norm(graph[a.node].p-graph[b.node].p),a.node});
    while (!open.empty()) {
        auto item=open.top();open.pop();int u=item.second;
        if (u==b.node) break;
        if (item.first>dist[u]+norm(graph[u].p-graph[b.node].p)+1e-9) continue;
        for (int j=0;j<int(graph[u].arcs.size());++j) {
            const auto& edge=graph[u].arcs[j];int v=edge.to;
            double d=dist[u]+edge.length;
            if (d+1e-10>=dist[v] || !allowed(edge.cuts,g,t)) continue;
            dist[v]=d;parent[v]=u;arc[v]=j;
            open.push({d+norm(graph[v].p-graph[b.node].p),v});
        }
    }
    if (!std::isfinite(dist[b.node])) return {};
    std::vector<int> nodes{b.node};
    while (nodes.back()!=a.node) nodes.push_back(parent[nodes.back()]);
    std::reverse(nodes.begin(),nodes.end());
    Corridor result{a.cells,a.cuts,{start.p,graph[a.node].p}};
    for (size_t k=1;k<nodes.size();++k) {
        int u=nodes[k-1],v=nodes[k];const auto& edge=graph[u].arcs[arc[v]];
        for (int c:edge.cells) append_cell(result.cells,c);
        append_cuts(result.cuts,edge.cuts);
        if (fallback) {
            auto door=m.cells[u].doors[arc[v]];result.spine.push_back((door.left+door.right)*.5);
        }
        result.spine.push_back(graph[v].p);
    }
    for (auto it=b.cells.rbegin();it!=b.cells.rend();++it) append_cell(result.cells,*it);
    append_cuts(result.cuts,b.cuts);
    result.spine.push_back(goal.p);
    return result;
}
void push_point(std::vector<Vec>& path,Vec p) {
    if (path.empty() || !same(path.back(),p)) path.push_back(p);
}
std::vector<Vec> funnel(const Corridor& corridor,Vec start,Vec goal) {
    std::vector<Portal> doors{{start,start}};
    for (size_t j=1;j<corridor.cells.size();++j) {
        int u=corridor.cells[j-1],v=corridor.cells[j];const auto& c=m.cells[u];
        auto it=std::find(c.neighbors.begin(),c.neighbors.end(),v);
        if (it==c.neighbors.end()) return {};
        doors.push_back(c.doors[it-c.neighbors.begin()]);
    }
    doors.push_back({goal,goal});
    std::vector<Vec> path{start};
    Vec apex=start,left=start,right=start;size_t ileft=0,iright=0;
    for (size_t j=1;j<doors.size();++j) {
        Vec lo=doors[j].left,ro=doors[j].right;
        if (orient(apex,right,ro)>=-1e-12) {
            if (same(apex,right) || orient(apex,left,ro)<1e-12) {right=ro;iright=j;}
            else {
                push_point(path,left);apex=left;right=left;iright=ileft;j=ileft;
                continue;
            }
        }
        if (orient(apex,left,lo)<=1e-12) {
            if (same(apex,left) || orient(apex,right,lo)>-1e-12) {left=lo;ileft=j;}
            else {
                push_point(path,right);apex=right;left=right;ileft=iright;j=iright;
            }
        }
    }
    push_point(path,goal);
    return path;
}
std::vector<int> path_cuts(const std::vector<Vec>& p) {
    std::vector<int> s;
    for (size_t i=1;i<p.size();++i) append_cuts(s,crossings(p[i-1],p[i]));
    return s;
}
} // namespace

void setup_planner(const World& w) {
    m=Planner{};m.world=&w;
    if (w.edges.empty() || w.rings.empty()) return;
    mesh(w);medial(w);build_faces(w);
    for (auto& n:m.axis) for (auto& e:n.arcs) e.cuts=crossings(n.p,m.axis[e.to].p);
    build_fallback_graph();
}
Route plan(const World& w,Vec p,Vec goal,const Strategy& guide,const Strategy& target) {
    if (m.world!=&w) setup_planner(w);
    Entry a=enter(w,p),b=enter(w,goal);
    if (a.cell<0 || b.cell<0) return {};
    auto direct=trace(a.p,a.cell,b.p,b.cell);
    auto direct_cuts=crossings(a.p,b.p);
    if (!allowed(crossings(p,a.p),guide,target) || !allowed(crossings(b.p,goal),guide,target)) return {};
    std::vector<Vec> line;
    if (!direct.empty() && direct_cuts.empty()) line={a.p,b.p};
    else {
        Corridor c=search(a,b,guide,target,false);
        if (c.cells.empty()) c=search(a,b,guide,target,true);
        if (c.cells.empty()) return {};
        line=funnel(c,a.p,b.p);
        if (line.empty() || path_cuts(line)!=c.cuts) line=std::move(c.spine);
    }
    Route result;
    push_point(result.points,p);
    for (Vec v:line) push_point(result.points,v);
    push_point(result.points,goal);
    result.strategy=strategy(int(w.rings.size()),path_cuts(result.points));
    return result;
}
Vec attract(const World& w,Route& route,Vec p) {
    const auto& path=route.points;
    if (path.empty()) {route.ref=route.att=0;return p;}
    if (path.size()==1) {route.ref=route.att=0;return path.front();}
    double best=infinity,ref=route.ref,station=0;
    for (size_t i=1;i<path.size() && station<=route.att+1e-10;++i) {
        Vec a=path[i-1],b=path[i];double len=norm(b-a),end=station+len;
        if (len>1e-12 && end>=route.ref) {
            double lo=std::max(0.,route.ref-station),hi=std::min(len,route.att-station);
            if (lo<=hi) {
                double s=std::clamp(dot(p-a,b-a)/len,lo,hi);
                double d=norm2(a+(b-a)*(s/len)-p);
                if (d<best) {best=d;ref=station+s;}
            }
        }
        station=end;
    }
    route.ref=ref;route.att=ref;station=0;
    Vec result=path.back();
    for (size_t i=1;i<path.size();++i) {
        Vec a=path[i-1],b=path[i];double len=norm(b-a),end=station+len;
        if (len>1e-12 && end>ref+1e-10) {
            double lo=std::max(ref,station),hi=std::min(end,ref+5.);
            Vec u=mix(a,b,(lo-station)/len),v=mix(a,b,(hi-station)/len);
            double t=disk_hidden(w,p,u,v);
            route.att=lo+t*(hi-lo);result=mix(u,v,t);
            if (t<1. || hi>=ref+5.-1e-10) break;
        }
        station=end;
    }
    return result;
}
double route_suffix(const Route& route) {
    double length=0.;
    for (size_t i=1;i<route.points.size();++i) length+=norm(route.points[i]-route.points[i-1]);
    return std::max(0.,length-route.att);
}
