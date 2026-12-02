"""Refine a nearly converged dual by sparse bound-constrained Newton steps."""
import numpy as np
from scipy.sparse import coo_matrix,diags
from scipy.sparse.linalg import spsolve


def refine(A,b,u,cap,gap,tol,maxiter=600):
    AT=A.T.tocsr()
    h=(AT@A).tocsc()
    u=np.clip(u,-cap,cap)
    diagonal=h.diagonal()
    for iteration in range(maxiter):
        residual=A@u-b
        gradient=AT@residual
        if gap(u)<=tol*.95:return u
        # A bound is fixed only when the local gradient points outward.
        fixed=((u<=-cap)&(gradient>0))|((u>=cap)&(gradient<0))
        free=np.flatnonzero(~fixed)
        if not len(free):return u
        hh=h[free,:][:,free]+diags(np.full(len(free),1.e-8))
        delta=np.zeros_like(u)
        delta[free]=spsolve(hh,-gradient[free])
        base=.5*(residual@residual)
        next_u=None
        for step in (1.,.5,.25,.125,.0625,.03125,.015625,.0078125,.00390625):
            proposal=np.clip(u+step*delta,-cap,cap)
            move=proposal-u
            r=A@proposal-b
            if gradient@move<0 and .5*(r@r)<=base+.01*(gradient@move):
                next_u=proposal
                break
        if next_u is None:
            step=.25/max(diagonal)
            next_u=np.clip(u-step*gradient,-cap,cap)
        u=next_u
    return u
