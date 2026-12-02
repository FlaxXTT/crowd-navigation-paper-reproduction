// Independent exhaustive check of the cut-end equivalence. This executable
// includes the implementation to enumerate its private half-edge table.
#include "../planning.cpp"
#include <fstream>
#include <iostream>
#include <set>
#include <stdexcept>

int main(int argc,char** argv) {
    if (argc<2) return 1;
    for (int arg=1;arg<argc;++arg) {
        std::ifstream in(argv[arg]);
        in.exceptions(std::ios::failbit|std::ios::badbit);
        int ticks,n,ng,nr;in>>ticks>>n>>ng>>nr;
        World w;
        for (int i=0;i<n;++i) {
            int k;in>>k;std::vector<Vec> ring(k);
            for (Vec& p:ring) in>>p.x>>p.y;
            for (int j=0;j<k;++j) w.edges.push_back({ring[j],ring[(j+1)%k],i});
            w.rings.push_back(std::move(ring));
        }
        setup_planner(w);
        auto code=[](int h){return (h%2?-1:1)*(1+h/2);};
        auto left=[](int h){const Cut& c=m.cuts[h/2];return h%2?c.ob:c.oa;};
        auto right=[](int h){const Cut& c=m.cuts[h/2];return h%2?c.oa:c.ob;};
        int pairs=0;
        for (int a=0;a<int(m.face_next.size());++a) {
            int traversed=0;
            for (int b=m.face_next[a];b!=a;b=m.face_next[b]) {
                if (b<0 || ++traversed>int(m.face_next.size())) throw std::runtime_error("broken face");
                Strategy s(n,2);
                auto write=[&](int i,int d) {
                    if (s[i]==2) s[i]=static_cast<signed char>(d);
                    else if (s[i]!=d) s[i]=0;
                };
                for (int sign:{-1,1}) {
                    const auto& next=sign<0?m.face_prev:m.face_next;
                    auto endpoint=[&](int h){return sign<0?left(h):right(h);};
                    std::set<int> singles{endpoint(a),endpoint(b^1)},both=singles;
                    int count=0;
                    for (int h=next[a];h!=b;h=next[h]) {
                        if (h<0 || ++count>int(next.size())) throw std::runtime_error("broken return branch");
                        singles.insert(endpoint(h));both.insert(left(h));both.insert(right(h));
                    }
                    if (singles!=both) throw std::runtime_error("side object sets differ");
                    for (int i:singles) write(i,sign);
                }
                for (auto& d:s) if (d==2) d=0;
                if (strategy(n,{code(a),code(b^1)})!=s) throw std::runtime_error("strategy differs");
                ++pairs;
            }
        }
        std::cout<<argv[arg]<<" ordered_face_pairs="<<pairs<<" endpoint_set_mismatches=0 strategy_mismatches=0\n";
    }
}
