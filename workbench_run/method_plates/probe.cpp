// Read geometry from stdin so the plate and the planner share one input.
#include "../../experiment/planning.cpp"
#include <iostream>
#include <iomanip>

Vec read_point() { Vec p; std::cin >> p.x >> p.y; return p; }
int main() {
    std::cout << std::setprecision(14);
    std::string mode;
    while (std::cin >> mode) {
        int n;
        std::cin >> n;
        if (mode == "map") {
            World w;
            for (int j=0;j<n;++j) {
                int count; std::cin >> count;
                std::vector<Vec> ring(count);
                for (auto &p:ring) p=read_point();
                for (int i=0;i<count;++i) w.edges.push_back({ring[i],ring[(i+1)%count],j});
                w.rings.push_back(ring);
            }
            setup_planner(w);
            int count; std::cin >> count;
            std::vector<Vec> route(count);
            for (auto &p:route) p=read_point();
            auto hits=path_cuts(route);
            for (size_t i=0;i<m.cuts.size();++i) {
                auto c=m.cuts[i];
                std::cout<<"cut "<<i+1<<" "<<c.a.x<<" "<<c.a.y<<" "<<c.b.x<<" "<<c.b.y<<" "<<c.oa<<" "<<c.ob<<"\n";
            }
            for(int h:hits) std::cout<<"hit "<<h<<"\n";
            for(auto decision:strategy(n,hits)) std::cout<<"decision "<<int(decision)<<"\n";
            auto dart=[](int k){return 2*(std::abs(k)-1)+(k<0);};
            for(size_t i=1;i<hits.size();++i) {
                int start=dart(hits[i-1]),end=dart(hits[i])^1;
                for(int sign:{-1,1}) {
                    auto &links=sign<0?m.face_prev:m.face_next;
                    int h=links[start];std::vector<int> branch;
                    while(h>=0 && h!=end && h!=start && branch.size()<links.size()) {
                        branch.push_back(h);h=links[h];
                    }
                    if(h==end) for (auto b:branch) std::cout<<"neighbor "<<(b/2+1)<<" "<<sign<<"\n";
                }
            }
        } else {
            for(int j=0;j<n;++j) {
                auto p=read_point(),q=read_point(),a=read_point(),b=read_point();
                World w; w.rings.resize(1);
                Nearby nearby;
                std::vector<Agent> people(2);people[0].p=p;
                if(mode=="edge") nearby.edges.push_back({a,b,0});
                else { people[1].p=a; people[1].v=b-a; nearby.agents.push_back(1); }
                auto s=velocity_strategy(w,people,0,nearby,q-p,1,mode=="agent");
                std::cout<<mode<<" "<<int(mode=="agent"?s[2]:s[0])<<"\n";
            }
        }
    }
}
