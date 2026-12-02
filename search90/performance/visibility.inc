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
