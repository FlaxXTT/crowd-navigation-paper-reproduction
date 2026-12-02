inline Audit sparse_fallback(const std::vector<Vec>& rhs,std::vector<Vec>& v,const std::vector<Link>& links,
                             const std::vector<double>& previous,double ratio,double tol,Audit out){
    const auto folder=::rescue_folder;
    {
        std::ofstream f(folder/"rescue_input.dat");
        f.exceptions(std::ios::badbit|std::ios::failbit);
        f<<std::setprecision(17)<<rhs.size()<<' '<<links.size()<<' '<<ratio<<' '<<tol<<'\n';
        for(auto p:rhs)f<<p.x<<' '<<p.y<<'\n';
        for(size_t k=0;k<links.size();++k){
            auto l=links[k];f<<l.i<<' '<<l.j<<' '<<l.tangent.x<<' '<<l.tangent.y<<' '<<l.a<<' '<<previous[k]<<'\n';
        }
    }
    const auto result=_wspawnlp(_P_WAIT,L"python",L"python",L"-I",L"search90/bottleneck/dual_rescue.py",folder.c_str(),nullptr);
    if(result!=0)throw std::runtime_error("sparse contact dual failed");
    std::ifstream f(folder/"rescue_output.dat");
    f.exceptions(std::ios::badbit|std::ios::failbit);
    std::vector<double> u(links.size());v=rhs;
    for(size_t k=0;k<u.size();++k){
        f>>u[k];auto l=links[k];
        if(!std::isfinite(u[k]))throw std::runtime_error("non-finite dual");
        v[l.i]=v[l.i]-l.tangent*u[k];
        if(l.j>=0)v[l.j]=v[l.j]+l.tangent*u[k];
    }
    out.residual=certified_gap(rhs,v,links,u,ratio);out.after=40*inner(v,v);
    if(!std::isfinite(out.residual)||out.residual>tol||!std::isfinite(out.after)||out.after>out.before+1e-8*std::max(1.,out.before))
        throw std::runtime_error("independent sparse certificate rejected");
    out.iterations+=131072;
    std::ofstream csv(folder/"sparse_calls.csv",std::ios::app);
    csv<<std::setprecision(17)<<rhs.size()<<','<<links.size()<<','<<out.residual<<','<<tol<<'\n';
    return out;
}
