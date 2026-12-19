"""Separate small-strain solver. Condensed incompatible modes, unilateral pin contacts.

Length in mm. Force in N. Radial gap is positive. The contact sensitivity study
has no friction or plastic history. Never use its elastic stresses as fracture data.
"""
import math
import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import splu
from design import STOCK

SIGNS = np.array([[-1,-1,-1],[1,-1,-1],[1,1,-1],[-1,1,-1],
                  [-1,-1,1],[1,-1,1],[1,1,1],[-1,1,1]])


def elasticity(mat):
    E,v = mat.E,mat.nu
    G = E/(2*(1+v))
    D = np.eye(6)*G
    D[:3,:3] = np.eye(3)*2*G + E*v/((1+v)*(1-2*v))
    return D


def grad(point):
    N = (1+SIGNS*point)/2
    return SIGNS*np.roll(N,1,axis=1)*np.roll(N,-1,axis=1)/2


def strain_matrix(dN):
    B = np.zeros((len(dN),6,dN.shape[1]*3))
    for j in range(3):
        B[:,j,j::3] = dN[:,:,j]
    for j,(a,b) in enumerate([(0,1),(0,2),(1,2)],3):
        B[:,j,a::3] = dN[:,:,b]
        B[:,j,b::3] = dN[:,:,a]
    return B


def integrate(xyz,D,retain=False):
    # Three internal quadratic functions x three vector components.
    X = xyz.transpose(0,2,1)
    J0 = X@grad(np.zeros(3))
    inv0 = np.linalg.inv(J0)
    V0 = np.linalg.det(J0)
    K = np.zeros((len(xyz),33,33))
    field = []
    for pt in SIGNS/math.sqrt(3):
        G = grad(pt)
        J = X@G
        V = np.linalg.det(J)
        regular = G@np.linalg.inv(J)
        enhanced = -2*pt[None,:,None]*inv0*(V0/V)[:,None,None]
        B = strain_matrix(np.concatenate((regular,enhanced),axis=1))
        DB = D@B
        K += (B.transpose(0,2,1)@DB)*V[:,None,None]
        if retain:
            field.append(DB)
    interior = np.linalg.solve(K[:,24:,24:],-K[:,24:,:24])
    condensed = K[:,:24,:24]+K[:,:24,24:]@interior
    return condensed,interior,field


def group_chunks(m):
    for key,indices in m.group.items():
        part = 'cheeks' if key in ('left','right') else key
        mat = STOCK[m.design[part][0]]
        ix = np.array(indices)-1
        for j in range(0,len(ix),512):
            I = ix[j:j+512]
            cells = m.cells[I]
            dofs = (3*cells[:,:,None]+np.arange(3)).reshape(-1,24)
            yield I, m.xyz[cells], dofs, elasticity(mat)


def assemble(m):
    size = len(m.nodes)*3
    K = sp.csr_matrix((size,size))
    for _,X,dofs,D in group_chunks(m):
        blocks = integrate(X,D)[0]
        r = np.repeat(dofs,24,axis=1).ravel()
        c = np.tile(dofs,(1,24)).ravel()
        K += sp.coo_matrix((blocks.ravel(),(r,c)),shape=K.shape).tocsr()
    return K


def recover(m,disp):
    """von Mises at all eight integration points, for any number of load cases."""
    values = np.empty((len(m.hex),8,disp.shape[1]))
    for I,X,dofs,D in group_chunks(m):
        _,condense,field = integrate(X,D,True)
        U = disp[dofs]
        ext = np.concatenate((U,condense@U),axis=1)
        for j,DB in enumerate(field):
            x,y,z,a,b,c = (DB@ext).transpose(1,0,2)
            values[I,j] = np.sqrt(((x-y)**2+(y-z)**2+(z-x)**2)/2+3*(a*a+b*b+c*c))
    return values


def idof(i,j):
    return (i-1)*3+j-1


def constraints(m,contact=False):
    locked = {idof(i,j) for k,v in m.bounds.items() for i in v
              for j in ((3,) if k=='fork' else (1,2,3))}
    dep = {}
    rad = []
    for ix,eq in enumerate(m.equations):
        if contact and ix in m.bearings:
            rad.append([(idof(i,j),-w) for i,j,w in eq])
            continue
        i,j,v = eq[0]
        dep[idof(i,j)] = [(idof(a,b),-w/v) for a,b,w in eq[1:]]
    size = len(m.nodes)*3
    independent = np.array([i for i in range(size) if i not in locked and i not in dep])
    col = {n:i for i,n in enumerate(independent)}
    r,c,w = list(independent),list(range(len(col))),[1.]*len(col)
    for i,terms in dep.items():
        for k,z in terms:
            r.append(i)
            c.append(col[k])
            w.append(z)
    P = sp.coo_matrix((w,(r,c)),shape=(size,len(col))).tocsc()
    if not contact:
        return P,None
    r,c,w = zip(*((i,j,z) for i,terms in enumerate(rad) for j,z in terms))
    B = sp.coo_matrix((w,(r,c)),shape=(len(rad),size)).tocsr()
    return P,B


def forces(m,steps):
    a = np.zeros((len(m.nodes),3,len(steps)))
    for j,step in enumerate(steps):
        for i,v in step.apply(m).items():
            a[i-1,:,j] += v
    return a.reshape(-1,len(steps))


def factor(K):
    return splu(K.tocsc(),permc_spec='MMD_AT_PLUS_A',diag_pivot_thresh=0.,
                options={'SymmetricMode':True})


def tied(m,K,F):
    P,_ = constraints(m)
    lu = factor(P.T@K@P)
    return P@lu.solve(P.T@F)


class Contact:
    """Exact reduction to contact coordinates for a piecewise-linear penalty law."""
    def __init__(self,m,K,kn=1.e5):
        P,B = constraints(m,True)
        self.P,self.B,self.K = P,B,K
        self.area = np.array([x[1] for x in m.bearings.values()])
        self.k = kn*self.area
        self.bp = (B@P).tocsr()
        self.W = self.bp.T@sp.diags(self.k)
        self.lu = factor(P.T@K@P+self.W@self.bp)
        # S maps an imposed contact displacement to actual bearing closure.
        # Avoid allocating N_dof × N_contact as a dense matrix.
        self.S = np.column_stack([self.bp@self.lu.solve(self.W[:,i:i+12].toarray())
                                  for i in range(0,len(self.k),12)])
        self.A = np.eye(len(self.k))-self.S

    def solve(self,f,gap=.05):
        # Positive closure compresses a contact only after taking up its gap.
        f0 = self.P.T@f
        y0 = self.bp@self.lu.solve(f0)
        active = np.ones(len(y0),dtype=bool)
        # Trace closure from a seated fit. At very small forces an in-plane
        # sliding mode may be free. Select its minimum-norm displacement and
        # independently test force equilibrium, including at every open node.
        if gap<0 or not math.isfinite(gap):
            raise ValueError('invalid gap')
        start = max(1.e-9,float(np.max(np.abs(y0))))
        schedule = [0.]
        while start<gap:
            schedule.append(start)
            start *= 2.
        if gap:
            schedule.append(gap)
        total = 0
        for distance in schedule:
            g = np.full(len(y0),float(distance))
            for iteration in range(1,51):
                total += 1
                free = ~active
                b = y0+self.S[:,active]@g[active]
                t = g.copy()
                if free.any():
                    t[free] = np.linalg.lstsq(self.A[np.ix_(free,free)],b[free],rcond=1e-10)[0]
                y = y0+self.S@t
                # Keep the previous state on an exactly touching, unloaded
                # facet. The final check below always uses the unsmoothed law.
                old,active = active,np.where(abs(y-g)<=1.e-12,active,y>g)
                if np.array_equal(old,active):
                    break
            else:
                raise ArithmeticError('bearing active set did not stabilize')
        u = self.P@self.lu.solve(f0+self.W@t)
        closure = self.B@u
        compression = self.k*np.maximum(closure-g,0)
        residual = self.P.T@(self.K@u+self.B.T@compression-f)
        err = np.linalg.norm(residual)/max(1,np.linalg.norm(f))
        if not np.isfinite(err) or err>1.e-5:
            raise ArithmeticError(f'bearing equilibrium {err}')
        return u, dict(iterations=total, active=int((compression>1.e-5).sum()), radial_gap_mm=gap,
                       pressure_MPa=float(max(compression/self.area)),
                       residual_ratio=float(err))
