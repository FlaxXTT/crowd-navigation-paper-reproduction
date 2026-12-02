// Independent primal-dual certificate with explicit stationarity residual.
inline double certified_gap(const std::vector<Vec>& rhs,const std::vector<Vec>& v,
                            const std::vector<Link>& links,const std::vector<double>& u,double ratio){
    std::vector<std::array<long double,2>> r(v.size());
    for(size_t i=0;i<v.size();++i){
        r[i]={static_cast<long double>(v[i].x)-rhs[i].x,static_cast<long double>(v[i].y)-rhs[i].y};
    }
    long double gap=0;
    for(size_t k=0;k<links.size();++k){
        const auto& l=links[k];
        const long double tx=l.tangent.x,ty=l.tangent.y,imp=u[k];
        const long double dx=static_cast<long double>(v[l.i].x)-(l.j<0?0.:v[l.j].x);
        const long double dy=static_cast<long double>(v[l.i].y)-(l.j<0?0.:v[l.j].y);
        const long double g=tx*dx+ty*dy;
        r[l.i][0]+=tx*imp;r[l.i][1]+=ty*imp;
        if(l.j>=0){
            // Use exactly the rounded cap used to define the numerical problem.
            const long double cap=ratio*l.a;
            if(std::abs(imp)>cap)throw std::runtime_error("infeasible dry impulse");
            r[l.j][0]-=tx*imp;r[l.j][1]-=ty*imp;
            gap+=cap*std::abs(g)-imp*g;
        }else{
            const long double e=l.a*g-imp;gap+=.5L*e*e/l.a;
        }
    }
    for(const auto& z:r)gap+=.5L*(z[0]*z[0]+z[1]*z[1]);
    return double(gap);
}
