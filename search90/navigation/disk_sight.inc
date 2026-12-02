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
