import argparse
import math
import os
from pathlib import Path
import subprocess
from trial import HERE,ROOT,save,sha

AREA='''
    // Estimate visible sector area by midpoint quadrature, clipping rays against static boundary segments.
    constexpr int rays=32;
    static const auto bases=[](){
        std::array<Vec,rays> r{};
        for(int k=0;k<rays;++k){ const double t=pi*((k+.5)/rays-.5); r[k]={std::cos(t),std::sin(t)}; }
        return r;
    }();
    double visible_fraction=1;
    if(n.world && norm2(d)>eps){
        std::array<double,rays> reach;reach.fill(stream_range);
        const Vec forward=unit(d), side{-forward.y,forward.x};
        const Vec span{stream_range,stream_range};
        walls.visit(bounds(a.p-span,a.p+span),[&](const Edge& wall){
            const Vec edge=wall.b-wall.a,offset=wall.a-a.p;
            for(int k=0;k<rays;++k){
                const Vec ray=forward*bases[k].x+side*bases[k].y;
                const double det=cross(ray,edge);
                if(std::abs(det)<eps)continue;
                const double depth=cross(offset,edge)/det;
                const double along=cross(offset,ray)/det;
                if(depth>=0 && depth<reach[k] && along>=0 && along<=1)reach[k]=depth;
            }
        });
        double sum=0;for(double length:reach)sum+=length*length;
        visible_fraction=std::max(1e-8,sum/(rays*stream_range*stream_range));
    }
    const double rho=std::min(1.0,6.0*radius*radius*count/(stream_range*stream_range*visible_fraction));
'''
KNN='''
    int visible=0;double far2=0;
    for(int j:n.agents){
        Vec delta=agents[j].p-a.p;
        if(norm2(delta)<=stream_range*stream_range && dot(delta,d)>=0 &&
           (!n.world || walls.visible(a.p,agents[j].p))){
            ++visible;far2=std::max(far2,norm2(delta));if(visible==10)break;
        }
    }
    const double radius2=visible==10?far2:stream_range*stream_range;
    const double rho=std::min(1.0,6.0*radius*radius*(visible==10?10:count)/std::max(radius2,1e-10));
'''

def create(mode):
    base=HERE/'deep/feb13-k5000-cost-radius'
    s=(base/'local.cpp').read_text(encoding='utf8')
    anchor='    const double rho=std::min(1.0,6.0*radius*radius*count/(stream_range*stream_range));'
    if mode in ('visiblearea','knn'):
        assert s.count(anchor)==1;s=s.replace(anchor,AREA if mode=='visiblearea' else KNN)
    elif mode=='vecmean':
        anchor='speed_sum/contributing*(1-incentive)'
        assert s.count(anchor)==1;s=s.replace(anchor,'norm(total)/contributing*(1-incentive)')
    else:raise ValueError(mode)
    d=HERE/'deep'/mode;d.mkdir(parents=True,exist_ok=True);src=d/'local.cpp';exe=d/'sim.exe'
    if src.exists() and src.read_text(encoding='utf8')!=s:raise ValueError('Source changed')
    src.write_text(s,encoding='utf8')
    cmd=['g++','-std=c++17','-O3','-DNDEBUG','-I.','-Iexperiment','-Iexperiment/vendor',
         os.path.relpath(src,ROOT),'experiment/sim.cpp','experiment/planning.cpp','-o',os.path.relpath(exe,ROOT)]
    subprocess.run(cmd,check=True,cwd=ROOT)
    save(d/'manifest.json',dict(diff_base=sha(base/'local.cpp'),source=sha(src),exe=sha(exe),command=cmd))


if __name__=='__main__':
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(2) as pool:list(pool.map(create,['visiblearea','knn','vecmean']))
