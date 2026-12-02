#define main inherited_demo_main
#include "../../experiment/sim.cpp"
#undef main
#include "../../experiment/planning.cpp"

std::string ids(const std::vector<int>& cuts){
    std::string out;
    for(int k:cuts){if(!out.empty())out+="|";out+=std::to_string(k);}
    return out;
}
int main(int argc,char** argv){
    if(argc!=5)return 2;
    Scene scene=load(argv[1]);const World& w=scene.world;setup_planner(w);
    const Vec p{std::stod(argv[2]),std::stod(argv[3])},goal=scene.requests[0].goal;
    fs::path out=argv[4];fs::create_directories(out);
    std::ofstream graphs(out/"graphs.csv"),arcs(out/"blocked.csv"),cuts(out/"cuts.csv"),hand(out/"manual.csv"),geo(out/"manual_summary.csv");
    std::ofstream nodes(out/"nodes.csv"),edges(out/"edges.csv"),segments(out/"witness_segments.csv"),portals(out/"cell53_doors.csv");
    nodes<<std::setprecision(16)<<"graph,node,x,y,cell,reachable_R,goal_R,can_reach_goal_R\n";
    edges<<"graph,from,to,cuts,allowed_R\n";
    segments<<std::setprecision(13)<<"leg,x0,y0,x1,y1,start_cell,end_cell,exact_cuts,allowed_R,min_clear_m,forward_R_vertices,reverse_L_vertices\n";
    portals<<std::setprecision(15)<<"from,to,ax,ay,bx,by,xmid,ymid,cuts_center_door,cuts_door_next\n";
    for(int src:{51,53,54})for(size_t kk=0;kk<m.cells[src].doors.size();++kk){
        auto portal=m.cells[src].doors[kk];int dest=m.cells[src].neighbors[kk];Vec mid=(portal.left+portal.right)*.5;
        portals<<src<<','<<dest<<','<<portal.left.x<<','<<portal.left.y<<','<<portal.right.x<<','<<portal.right.y<<','
               <<mid.x<<','<<mid.y<<','<<ids(crossings(m.cells[src].mid,mid))<<','<<ids(crossings(mid,m.cells[dest].mid))<<'\n';
    }
    graphs<<"side,graph,start_cell,goal_cell,start_node,goal_node,reachable,total,goal_reached,start_link_cuts,goal_link_cuts,returned_vertices\n";
    arcs<<"side,graph,src,to,cuts\n";
    cuts<<"cut,oa,ob,ax,ay,bx,by\n";
    for(size_t k=0;k<m.cuts.size();++k){
        auto c=m.cuts[k];cuts<<k+1<<','<<c.oa<<','<<c.ob<<','<<c.a.x<<','<<c.a.y<<','<<c.b.x<<','<<c.b.y<<'\n';
    }
    auto a=enter(w,p),b=enter(w,goal);
    for(int sign:{-1,1}){
        Strategy s(w.rings.size());s[2]=sign;
        auto rr=plan(w,p,goal,{},s);
        for(bool fallback:{false,true}){
            const auto& g=fallback?m.fallback:m.axis;
            auto aa=attach(a,g,{},s,false,fallback),bb=attach(b,g,{},s,true,fallback);
            std::vector<int> stack;if(aa.node>=0)stack.push_back(aa.node);
            std::vector<bool> seen(g.size());if(aa.node>=0)seen[aa.node]=true;
            while(!stack.empty()){
                int n=stack.back();stack.pop_back();
                for(const auto& e:g[n].arcs){
                    if(!allowed(e.cuts,{},s)){arcs<<sign<<','<<fallback<<','<<n<<','<<e.to<<','<<ids(e.cuts)<<'\n';continue;}
                    if(!seen[e.to]){seen[e.to]=true;stack.push_back(e.to);}
                }
            }
            graphs<<sign<<','<<fallback<<','<<a.cell<<','<<b.cell<<','<<aa.node<<','<<bb.node<<','<<std::count(seen.begin(),seen.end(),true)<<','
              <<g.size()<<','<<(bb.node>=0&&seen[bb.node])<<','<<ids(aa.cuts)<<','<<ids(bb.cuts)<<','<<rr.points.size()<<'\n';
            std::vector<bool> back(g.size());
            if(bb.node>=0)back[bb.node]=true;
            for(size_t it=0;it<g.size();++it){
                bool change=false;
                for(size_t u=0;u<g.size();++u)if(!back[u])for(const auto& e:g[u].arcs)
                    if(back[e.to]&&allowed(e.cuts,{},s)){change=true;back[u]=true;break;}
                if(!change)break;
            }
            if(sign==-1)for(size_t k=0;k<g.size();++k){
                nodes<<fallback<<','<<k<<','<<g[k].p.x<<','<<g[k].p.y<<','<<g[k].cell<<','<<seen[k]<<','<<(int(k)==bb.node)<<','<<back[k]<<'\n';
                for(auto& e:g[k].arcs)edges<<fallback<<','<<k<<','<<e.to<<','<<ids(e.cuts)<<','<<allowed(e.cuts,{},s)<<'\n';
            }
        }
    }
    // Author-independent geometry witness via an x=3.5 m line west of the pillar.
    std::vector<Vec> way={p,{3.5,7.6},{3.5,6.5},{3.5,5.4},{4.5,4.5},{10.6,2.5},{12.5,2.5},{19.5,4.45},{21.5,12.5},goal};
    std::ofstream prefixes(out/"witness_prefix_suffix.csv");
    prefixes<<"waypoint,x,y,start_to_point_R,point_to_goal_R,goal_to_point_L,point_to_start_L\n";
    Strategy rhs(w.rings.size()),lhs(w.rings.size());rhs[2]=-1;lhs[2]=1;
    for(size_t i=0;i<way.size();++i){
        Vec q=way[i];
        prefixes<<i<<','<<q.x<<','<<q.y<<','<<plan(w,p,q,{},rhs).points.size()<<','<<plan(w,q,goal,{},rhs).points.size()<<','
                <<plan(w,goal,q,{},lhs).points.size()<<','<<plan(w,q,p,{},lhs).points.size()<<'\n';
    }
    std::vector<Vec> routed;
    for(size_t k=1;k<way.size();++k){
        auto rr=plan(w,way[k-1],way[k],{},{});
        if(rr.points.empty())break;
        for(Vec v:rr.points)push_point(routed,v);
    }
    hand<<"which,vertex,x,y\n";geo<<"which,cuts,small_strategy,min_clear_m,cut_R_allows\n";
    for(auto name:{"manual","routed"}){
        const auto& path=std::string(name)=="manual"?way:routed;
        auto seq=path_cuts(path);auto s=strategy(w.rings.size(),seq);
        Strategy target(w.rings.size());target[2]=-1;
        double clear=infinity;
        for(size_t k=0;k<path.size();++k){
            hand<<name<<','<<k<<','<<path[k].x<<','<<path[k].y<<'\n';
            if(!k)continue;
            double segmentClear=infinity;
            // Segment distance from both endpoint sets. Proper intersections have zero clearance.
            for(auto e:w.edges){
                if(crosses(path[k-1],path[k],e)||crosses(path[k],path[k-1],e)){segmentClear=0;continue;}
                segmentClear=std::min({segmentClear,norm(path[k-1]-project(path[k-1],e.a,e.b)),norm(path[k]-project(path[k],e.a,e.b)),
                    norm(e.a-project(e.a,path[k-1],path[k])),norm(e.b-project(e.b,path[k-1],path[k]))});
            }
            clear=std::min(clear,segmentClear);
            if(std::string(name)=="manual"){
                Vec pp=path[k-1],qq=path[k];
                Strategy inverse(w.rings.size());inverse[2]=1;
                auto fwd=plan(w,pp,qq,{},target),rev=plan(w,qq,pp,{},inverse);
                auto cw=crossings(pp,qq);
                segments<<k<<','<<pp.x<<','<<pp.y<<','<<qq.x<<','<<qq.y<<','<<enter(w,pp).cell<<','<<enter(w,qq).cell<<','
                   <<ids(cw)<<','<<allowed(cw,{},target)<<','<<segmentClear<<','<<fwd.points.size()<<','<<rev.points.size()<<'\n';
            }
        }
        geo<<name<<','<<ids(seq)<<','<<int(s[2])<<','<<clear<<','<<allowed(seq,{},target)<<'\n';
    }
}
