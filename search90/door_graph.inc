// Last-resort routing inside convex clearance cells. Unlike a centre-based
// graph, entering a tall cell does not force a trip through its centroid.
struct DoorArc {int to,cell; double length; std::vector<int> cuts;};
struct DoorNode {Vec p; std::vector<DoorArc> arcs;};
struct DoorGraph {std::vector<DoorNode> nodes; std::vector<std::vector<int>> by_cell;};
DoorGraph door_graph;

void build_door_graph(){
    door_graph=DoorGraph{};
    door_graph.by_cell.resize(m.cells.size());
    for(int u=0;u<int(m.cells.size());++u){
        const auto& c=m.cells[u];
        for(int j=0;j<int(c.neighbors.size());++j){
            const int v=c.neighbors[j];
            if(v<=u)continue;
            const Vec a=c.doors[j].left,b=c.doors[j].right,axis=b-a;
            const double area=norm2(axis);
            if(area<1e-20)continue;
            std::vector<double> breaks{0,1};
            auto split=[&](double h){if(h>0 && h<1)breaks.push_back(h);};
            for(const auto& cut:m.cuts){
                const Vec d=cut.b-cut.a;
                const double det=cross(axis,d);
                if(std::abs(det)>1e-14){
                    const double s=cross(cut.a-a,axis)/det;
                    if(s>=-1e-10 && s<=1+1e-10)split(cross(cut.a-a,d)/det);
                }else if(std::abs(cross(cut.a-a,axis))<1e-10*norm(axis)){
                    split(dot(cut.a-a,axis)/area);split(dot(cut.b-a,axis)/area);
                }
            }
            std::sort(breaks.begin(),breaks.end());
            for(size_t k=1;k<breaks.size();++k){
                if((breaks[k]-breaks[k-1])*std::sqrt(area)<1e-10)continue;
                const int id=int(door_graph.nodes.size());
                door_graph.nodes.push_back({mix(a,b,(breaks[k]+breaks[k-1])*.5),{}});
                door_graph.by_cell[u].push_back(id);door_graph.by_cell[v].push_back(id);
            }
        }
    }
    for(int cell=0;cell<int(m.cells.size());++cell){
        const auto& ids=door_graph.by_cell[cell];
        for(int from:ids)for(int to:ids)if(from!=to){
            auto& origin=door_graph.nodes[from];Vec dest=door_graph.nodes[to].p;
            origin.arcs.push_back({to,cell,norm(dest-origin.p),crossings(origin.p,dest)});
        }
    }
}

Corridor via_doors(Entry a,Entry b,const Strategy& guide,const Strategy& target){
    if(a.cell==b.cell && allowed(crossings(a.p,b.p),guide,target))
        return {{a.cell},crossings(a.p,b.p),{a.p,b.p}};
    const auto& nodes=door_graph.nodes;
    const int sink=int(nodes.size());
    std::vector<double> distance(sink+1,infinity);
    std::vector<int> parent(sink+1,-1),incoming_cell(sink+1,-1);
    std::vector<bool> is_exit(sink,false);
    using Item=std::pair<double,int>;
    std::priority_queue<Item,std::vector<Item>,std::greater<Item>> open;
    auto offer=[&](int to,int from,int cell,double score){
        if(score>=distance[to]-1e-11)return;
        parent[to]=from;incoming_cell[to]=cell;distance[to]=score;
        open.push({score+(to==sink?0:norm(nodes[to].p-b.p)),to});
    };
    for(int v:door_graph.by_cell[a.cell])
        if(allowed(crossings(a.p,nodes[v].p),guide,target))offer(v,-1,a.cell,norm(nodes[v].p-a.p));
    for(int u:door_graph.by_cell[b.cell])is_exit[u]=allowed(crossings(nodes[u].p,b.p),guide,target);
    while(!open.empty()){
        const auto [f,u]=open.top();open.pop();if(u==sink)break;
        if(f>distance[u]+norm(nodes[u].p-b.p)+1e-9)continue;
        if(is_exit[u])offer(sink,u,b.cell,distance[u]+norm(nodes[u].p-b.p));
        for(const auto& edge:nodes[u].arcs)if(allowed(edge.cuts,guide,target))
            offer(edge.to,u,edge.cell,distance[u]+edge.length);
    }
    if(!std::isfinite(distance[sink]))return {};
    std::vector<int> ids;
    for(int u=sink;u>=0;u=parent[u])ids.push_back(u);
    Corridor route{{},{},{a.p}};
    for(auto it=ids.rbegin();it!=ids.rend();++it){
        int u=*it;append_cell(route.cells,incoming_cell[u]);
        push_point(route.spine,u==sink?b.p:nodes[u].p);
    }
    route.cuts=path_cuts(route.spine);
    return route;
}
