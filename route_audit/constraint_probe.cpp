// Query the frozen planner with the exact same geometry, start and goal.
#include "model.hpp"
#include <iomanip>
#include <iostream>
#include <string>
int main() {
    World w;
    int count=0;
    std::cin >> count;
    for (int i=0;i<count;++i) {
        int n; std::cin >> n;
        std::vector<Vec> ring(n);
        for (auto& p:ring) std::cin>>p.x>>p.y;
        for (int j=0;j<n;++j) w.edges.push_back({ring[j],ring[(j+1)%n],i});
        w.rings.push_back(std::move(ring));
    }
    setup_planner(w);
    Vec p,g;std::cin>>p.x>>p.y>>g.x>>g.y;
    std::string label;
    std::cout<<std::setprecision(17);
    while (std::cin>>label>>count) {
        Strategy target(count);
        for (auto& v:target) {int x;std::cin>>x;v=static_cast<signed char>(x);}
        auto path=plan(w,p,g,Strategy(w.rings.size(),0),target);
        std::cout<<label<<' '<<path.points.size();
        for(auto point:path.points)std::cout<<' '<<point.x<<' '<<point.y;
        std::cout<<'\n';
    }
}
