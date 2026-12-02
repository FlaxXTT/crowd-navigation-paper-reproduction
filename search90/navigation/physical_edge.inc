// Visible fragments have the same orientation as their generating ring edge.
// Only their owning edge participates in the strategy decision. Preserve
// fragments as given when a synthetic caller supplies no physical ring.
Edge strategy_boundary(const World& world, const Edge& fragment) {
    if (fragment.obj<0 || size_t(fragment.obj)>=world.rings.size()) return fragment;
    const auto& ring=world.rings[fragment.obj];
    const Vec midpoint=(fragment.a+fragment.b)*.5;
    for(size_t i=0;i<ring.size();++i) {
        Vec a=ring[i],b=ring[(i+1)%ring.size()];
        Vec d=b-a;
        if(dot(fragment.b-fragment.a,d)<=0) continue;
        double t=dot(midpoint-a,d)/norm2(d);
        if(t>=0 && t<=1 && norm2(a+d*t-midpoint)<1e-16)
            return {a,b,fragment.obj};
    }
    return fragment;
}
