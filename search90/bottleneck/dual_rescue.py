"""Independently solve the same bounded least-squares dual; the simulator checks the returned certificate."""
from pathlib import Path
import sys
import numpy as np
from scipy.optimize import lsq_linear,minimize
from scipy.sparse import coo_matrix


def solve(folder,refine=None):
    with (folder/'rescue_input.dat').open() as stream:
        n,m,ratio,tol=stream.readline().split()
        n,m=int(n),int(m);ratio,tol=float(ratio),float(tol)
        rhs=np.loadtxt(stream,max_rows=n).reshape(n,2)
        edges=np.loadtxt(stream).reshape(m,6)
    i,j=edges[:,:2].T.astype(int);nx,ny,a,guess=edges[:,2:].T
    k=np.arange(m);pair=j>=0;wall=~pair
    rows=np.r_[2*i,2*i+1,2*j[pair],2*j[pair]+1,2*n+np.arange(wall.sum())]
    cols=np.r_[k,k,k[pair],k[pair],k[wall]]
    coefs=np.r_[nx,ny,-nx[pair],-ny[pair],1/np.sqrt(a[wall])]
    A=coo_matrix((coefs,(rows,cols)),shape=(2*n+wall.sum(),m)).tocsr();AT=A.T.tocsr()
    b=np.r_[rhs.ravel(),np.zeros(wall.sum())]
    cap=np.where(pair,a*ratio,np.inf)
    def gap(u):
        residual=b-A@u
        slip=AT@residual
        return (cap[pair]*abs(slip[pair])-u[pair]*slip[pair]).sum()+.5*(a[wall]*slip[wall]**2).sum()
    u=guess.copy(); bounds=list(zip(-cap,cap))
    if refine is not None:
        u=refine(A,b,u,cap,gap,tol)
        if not np.isfinite(u).all() or gap(u)>tol:
            raise ValueError(f'Active-set dual gap: {gap(u)} > {tol}')
        np.savetxt(folder/'rescue_output.dat',u,fmt='%.17g')
        return
    def objective(x):
        r=A@x-b
        return .5*(r@r),AT@r
    for _ in range(3):
        result=minimize(objective,u,jac=True,bounds=bounds,method='L-BFGS-B',
                        options=dict(ftol=1e-16,gtol=1e-13,maxiter=5000,maxcor=40))
        u=np.clip(result.x,-cap,cap)
        if gap(u)<=tol*.8:break
        # The quadratic subproblem is linear least squares in delta impulses.
        res=lsq_linear(A,b-A@u,bounds=(-cap-u,cap-u),tol=1e-13,lsmr_tol=1e-14,
                       max_iter=200,lsmr_maxiter=min(20000,8*m))
        u=np.clip(u+res.x,-cap,cap)
        if gap(u)<=tol*.8:break
    if not np.isfinite(u).all() or gap(u)>tol:raise ValueError(f'Cannot certify dual: {gap(u)} > {tol}')
    np.savetxt(folder/'rescue_output.dat',u,fmt='%.17g')


if __name__=='__main__':solve(Path(sys.argv[1]))
