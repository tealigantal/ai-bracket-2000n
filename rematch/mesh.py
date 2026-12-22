"""Conforming C3D8I webs, shoe and pins. Ideal sliding radial bearing equations."""
from collections import defaultdict
import math
import numpy as np

from design import BUSH, CENTRE, LENGTH, amounts, profile, validate


def span(a,b,n):
    return [a+(b-a)*i/n for i in range(n+1)]


def split(stations,counts):
    seq = [stations[0]]
    for a,b,n in zip(stations[:-1],stations[1:],counts,strict=True):
        seq.extend(span(a,b,n)[1:])
    return seq


def perimeter(n,w,h):
    q = [(w,-h),(w,h),(-w,h),(-w,-h),(w,-h)]
    return [(x+(u-x)*i/n,z+(v-z)*i/n) for (x,z),(u,v) in zip(q,q[1:])
            for i in range(n)]


def ring(n,r):
    return [(r*math.cos(math.tau*(i/(4*n)-.125)),
             r*math.sin(math.tau*(i/(4*n)-.125))) for i in range(4*n)]


class CrossSection:
    def __init__(self):
        self.xy, self.quads, self.ids = [], [], {}

    def node(self,x,z):
        key = round(x,8),round(z,8)
        if key not in self.ids:
            self.ids[key] = len(self.xy)
            self.xy.append(key)
        return self.ids[key]

    def web(self,a,b,k,n):
        xa,la,ha = a
        xb,lb,hb = b
        prev = None
        for t in span(0,1,k):
            lo = la+(lb-la)*t
            hi = ha+(hb-ha)*t
            col = [self.node(xa+(xb-xa)*t,z) for z in span(lo,hi,n)]
            if prev is not None:
                self.quads.extend((prev[i],col[i],col[i+1],prev[i+1]) for i in range(n))
            prev = col

    def annulus(self,x0,inner,outer,k):
        N = len(inner)
        for j,t in enumerate(span(0,1,k)):
            arc = [self.node(x0+x+(u-x)*t,z+(v-z)*t)
                   for (x,z),(u,v) in zip(inner,outer)]
            if j:
                self.quads.extend((old[i-1],arc[i-1],arc[i],old[i]) for i in range(N))
            old = arc


class Assembly:
    def __init__(self,d,level):
        validate(d)
        self.design, self.level = d, level
        self.nodes, self.ids, self.hex = [], {}, []
        self.group = defaultdict(list)
        self.face = []  # pad pressure face
        self.equations = []
        self.bearings = {}
        self.bounds = defaultdict(list)
        self.width = d['arm'][1]
        self.build()

    def node(self,family,x,y,z):
        key = (family,round(x,8),round(y,8),round(z,8))
        if key not in self.ids:
            self.nodes.append(key[1:])
            self.ids[key] = len(self.nodes)
        return self.ids[key]

    def at(self,family,x,y,z):
        return self.ids[family,round(x,8),round(y,8),round(z,8)]

    def brick(self,group,verts):
        self.hex.append(tuple(verts))
        self.group[group].append(len(self.hex))

    def extrude(self,name,sec,ys):
        prev = None
        for y in reversed(ys):
            col = [self.node(name,x,y,z) for x,z in sec.xy]
            if prev is not None:
                for q in sec.quads:
                    self.brick(name,[layer[i] for layer in (prev,col) for i in q])
            prev = col

    def build(self):
        d, g = self.design, self.level
        if g not in range(1,5):
            raise ValueError('level')
        n,k = 2*g+2,g+1
        b,t,p = self.width,d['cheeks'][1],d['pad'][1]
        arm_y = span(-b/2,b/2,2*g)
        left, right = span(-12-t,-12,g),span(12,12+t,g)
        def plate(which):
            sec = CrossSection()
            stations = profile(d,which)
            counts = [0,4*k,0,7*k,8*k,4*k,4*k] if which=='arm' else [5*k,4*k,0]
            for (a,h),count in zip(zip(stations,stations[1:]),counts,strict=True):
                if count:
                    sec.web(a,h,count,n)
                else:
                    x = (a[0]+h[0])/2
                    r = d['pivot' if x==0 else 'output'][1]/2 + BUSH
                    sec.annulus(x,ring(n,r),perimeter(n,18,a[2]),k)
            return sec
        self.extrude('arm',plate('arm'),arm_y)
        cheek = plate('cheeks')
        self.extrude('left',cheek,left)
        self.extrude('right',cheek,right)

        # Consistent mesh across the entire arm/shoe attachment.
        xx = split([270,280,290,300,310,320,330],[k]*6)
        yy = split([-55,-50,-35,-20,-15,-b/2,0,b/2,15,20,35,50,55],
                   [g,k,k,g,k,g,g,k,g,k,k,g])
        for l,z in enumerate(span(-30,-30+p,g)):
            grid = [[self.node('arm',x,y,z) for y in yy] for x in xx]
            if l:
                for i in range(len(xx)-1):
                    for j in range(len(yy)-1):
                        verts = [layer[ii][jj] for layer in (old,grid)
                                 for ii,jj in ((i,j),(i+1,j),(i+1,j+1),(i,j+1))]
                        self.brick('pad',verts)
                        if l==1:
                            self.face.append(verts[:4])
            old = grid

        for pin in ('pivot','output'):
            x0 = CENTRE[pin]
            r = d[pin][1]/2
            R = LENGTH[pin]/2
            sec = CrossSection()
            c = r*.42
            sec.web((x0-c,-c,c),(x0+c,-c,c),n,n)
            sec.annulus(x0,perimeter(n,c,c),ring(n,r),k)
            end, cap = (12,12+t) if pin=='pivot' else (10,15)
            counts = [g,2*g,g,g,2*g,g]
            if pin=='pivot':
                ys = split([-R,-cap,-end,-b/2,0,b/2,end,cap,R],
                           [g,g,2*g,g,g,2*g,g,g])
            else:
                ys = split([-R,-end,-b/2,0,b/2,end,R],counts)
            self.extrude(pin,sec,ys)
            # Evaluate the motion of a captive sleeve at its outer radius.
            # Tying unequal radii node-to-node creates a spurious couple when
            # the pin tilts. Extrapolation from its centre preserves rigid spins.
            scale = (r+BUSH)/r
            def sleeve(a,s,y,j):
                mid = self.at(pin,x0,y,0)
                return [(a,j,1.),(s,j,-scale),(mid,j,scale-1.)]
            for (x,z),(u,v) in zip(ring(n,r),ring(n,r+BUSH)):
                if pin=='pivot':
                    for side,Y in [('left',left),('right',right)]:
                        for y in Y:
                            a = self.at(side,x0+u,y,v)
                            s = self.at(pin,x0+x,y,z)
                            for j in (1,2,3):
                                self.equations.append(sleeve(a,s,y,j))
                for y in arm_y:
                    a = self.at('arm',x0+u,y,v)
                    s = self.at(pin,x0+x,y,z)
                    # Concentric bearing. Allow rotation about y. At midspan a collar
                    # retains the shaft axially, without clamping all axial stations.
                    terms = [(a,1,x/r),(a,3,z/r),(s,1,-x/r),(s,3,-z/r)]
                    terms = [t for t in terms if abs(t[2])>1.e-10]
                    terms.sort(key=lambda t:-abs(t[-1]))
                    area = (math.tau*r/(4*n))*(b/(2*g))*(.5 if abs(y)==b/2 else 1.)
                    self.bearings[len(self.equations)] = (pin,area)
                    self.equations.append(terms)
                    if y==0:
                        self.equations.append(sleeve(a,s,y,2))

        for (fam,x,y,z),i in self.ids.items():
            if fam in ('left','right') and x==-100:
                self.bounds[fam].append(i)
            if fam=='output' and abs(y)==15:
                self.bounds['fork'].append(i)
        self.xyz = np.array(self.nodes)
        self.cells = np.array(self.hex)-1
        self.centres = self.xyz[self.cells].mean(axis=1)
        self.probe = self.at('arm',300,0,-30)
        self.corners = [self.at('arm',300,y,-30) for y in (-35,0,35)]
        self.root = self.bounds['left']+self.bounds['right']+self.bounds['fork']
        self.check()

    def check(self):
        if len(np.unique(self.cells))!=len(self.xyz):
            raise ValueError('orphan nodes')
        dependent = [eq[0][:2] for eq in self.equations]
        if len(dependent)!=len(set(dependent)):
            raise ValueError('duplicate dependent dof')
        # Integrate the trilinear Jacobian with eight Gauss points per element.
        signs = np.array([[-1,-1,-1],[1,-1,-1],[1,1,-1],[-1,1,-1],
                          [-1,-1,1],[1,-1,1],[1,1,1],[-1,1,1]])
        jac = []
        for pt in signs/math.sqrt(3):
            n = (1+signs*pt)/2
            grads = signs*np.roll(n,1,1)*np.roll(n,-1,1)/2
            jac.append(np.linalg.det(self.xyz[self.cells].transpose(0,2,1)@grads))
        if np.min(jac)<=0:
            raise ValueError('inverted element')
        self.vol = np.sum(jac,axis=0)
        exact = amounts(self.design)[1]
        self.vol_error = {}
        for family,ids in self.group.items():
            true = exact['cheeks']/2 if family in ('left','right') else exact[family]
            self.vol_error[family] = float(np.sum(self.vol[np.array(ids)-1])/true-1)
        if max(map(abs,self.vol_error.values()))>.03:
            raise ValueError('volume mismatch')

    def weights(self,offset=0):
        """Flat rectangular 20 × 30 mm shoe contact at y = 0, ±35."""
        w = defaultdict(float)
        for face in self.face:
            xyz = self.xyz[np.array(face)-1]
            xm,ym,_ = xyz.mean(axis=0)
            if abs(xm-300)>10 or abs(ym-offset)>15:
                continue
            area = np.ptp(xyz[:,0])*np.ptp(xyz[:,1])
            for i in face:
                w[i] += area/2400
        if (not math.isclose(sum(w.values()),1) or
            not np.allclose(sum(v*self.xyz[i-1] for i,v in w.items()),(300,offset,-30))):
            raise ValueError('load patch')
        return dict(w)

    def load(self,normal=0.,offset=0,lateral=0.,torque=0.):
        forces = defaultdict(lambda:np.zeros(3))
        for i,w in self.weights(offset).items():
            forces[i][2] += w*normal
        if lateral:
            # Push the appropriate side face through the shoe's geometric centre.
            y = -55 if lateral>0 else 55
            nx,nz = 2*(self.level+1),self.level
            for i,x in enumerate(span(290,310,nx)):
                for j,z in enumerate(span(-30,-30+self.design['pad'][1],nz)):
                    v = (.5 if i in (0,nx) else 1.)*(.5 if j in (0,nz) else 1.)
                    forces[self.at('arm',x,y,z)][1] += lateral*v/(nx*nz)
        if torque:
            # Couple about the long attachment line (local x), N·m to N·mm.
            for y in (-35,35):
                for i,w in self.weights(y).items():
                    forces[i][2] += w*(torque*1000/(2*y))
        return dict(forces)
