// A supplemental, finite-range normal penalty on live solid-cell hulls.
// Original ring forces are computed first and retained. Units: mm, N.
// Each query supplies an upper bound (convex combination of support points)
// and a lower bound (projected separation). Abandon the increment on failure.
struct Envelope { Vec lo,hi; };
struct D {double x,y,z;};
FN D lift(Vec x){return D{x.x,x.y,x.z};}
FN D operator+(D a,D b){return D{a.x+b.x,a.y+b.y,a.z+b.z};}
FN D operator-(D a,D b){return D{a.x-b.x,a.y-b.y,a.z-b.z};}
FN D operator*(D a,double t){return D{a.x*t,a.y*t,a.z*t};}
FN double dp(D a,D b){return a.x*b.x+a.y*b.y+a.z*b.z;}
FN D cp(D a,D b){return D{a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x};}
FN double sqr3(D a){return dp(a,a);}
FN Vec bottom(Vec p,Vec q){return xyz(fminf(p.x,q.x),fminf(p.y,q.y),fminf(p.z,q.z));}
FN Vec top(Vec p,Vec q){return xyz(fmaxf(p.x,q.x),fmaxf(p.y,q.y),fmaxf(p.z,q.z));}
FN float biggest(Vec p){return fmaxf(p.x,fmaxf(p.y,p.z));}
FN float apart(Envelope a,Envelope b){return biggest(top(a.lo-b.hi,b.lo-a.hi));}
FN void fail_guard(int code,int* bad,int step,int* diag){
    atomicCAS(bad,0,step);
    atomicOr(diag,code);
}
ENTRY guard_bounds(int n,const int* cells,const Vec* X,const Vec* U,const Event* ev,
                   Envelope* box,Envelope* base,int* used,int first,float margin,
                   int* bad,const int* step,int* diag){
    int i=blockIdx.x*blockDim.x+threadIdx.x;
    if(!i&&first)*used=0;
    if(i>=n||ev[i].dead)return;
    Vec a=xyz(1.e15f,1.e15f,1.e15f),b=a*(-1.f);
    #pragma unroll
    for(int j=0;j<8;j++){
        int k=cells[i*8+j];
        Vec x=X[k]+U[k];
        a=bottom(a,x);b=top(b,x);
    }
    if(!isfinite(a.x+a.y+a.z+b.x+b.y+b.z)||biggest(top(b,a*(-1.f)))>1500.f)
        fail_guard(1,bad,*step,diag);
    box[i]=Envelope{a,b};
    if(first)base[i]=box[i];
    else if(biggest(top(base[i].lo-a,b-base[i].hi))>margin)fail_guard(2,bad,*step,diag);
}
ENTRY guard_pairs(int na,int nb,const int* metal,const int* shaft,const Event* ev,
                  const Envelope* boxes,float radius,int capacity,int* used,int2* pairs,
                  Vec* axis,int* bad,const int* it,int* diag){
    int ia=blockIdx.x;
    if(ia>=na)return;
    int i=metal[ia];
    if(ev[i].dead)return;
    Envelope a=boxes[i];
    for(int j=threadIdx.x;j<nb;j+=blockDim.x){
        int k=shaft[j];
        if(ev[k].dead)continue;
        Envelope b=boxes[k];
        if(apart(a,b)<=radius){
            int index=atomicAdd(used,1);
            if(index>=capacity){fail_guard(4,bad,*it,diag);return;}
            pairs[index]=make_int2(i,k);
            axis[index]=(a.lo-b.lo)+(a.hi-b.hi);
        }
    }
}
struct Support {D r; int a,b;};
struct Candidate {
    Support p,q,r;
    double w0,w1,w2;
    D nearest;
    double d2;
    int count;
};
// Closest point to the origin on faces containing the new support point.
// An old-only face cannot improve its previous minimum. An origin inside a
// tetrahedron has no positive separating projection and cannot be accepted.
FN void segment(Candidate& s,Support p,Support q){
    D e=q.r-p.r;
    double t=-dp(p.r,e),l=sqr3(e);
    if(!(t>0. && t<l))return;
    t/=l;
    D x=p.r+e*t;
    double d=sqr3(x);
    if(d<s.d2)s=Candidate{p,q,p,1.-t,t,0.,x,d,2};
}
FN void triangle(Candidate& s,Support p,Support q,Support r){
    D a=q.r-p.r,b=r.r-p.r,n=cp(a,b);
    double den=sqr3(n);
    if(!(den>1.e-25))return;
    double v=dp(cp(b,p.r),n)/den,w=dp(cp(p.r,a),n)/den;
    double u=1.-v-w;
    if(!(v>0. && w>0. && u>0.))return;
    D x=p.r*u+q.r*v+r.r*w;
    double d=sqr3(x);
    if(d<s.d2)s=Candidate{p,q,r,u,v,w,x,d,3};
}
FN Candidate descend(Support p,const Candidate& old){
    Candidate best={p,p,p,1.,0.,0.,p.r,sqr3(p.r),1};
    if(old.count){
        segment(best,p,old.p);
        if(old.count>=2){
            segment(best,p,old.q);
            triangle(best,p,old.p,old.q);
            if(old.count==3){
                segment(best,p,old.r);
                triangle(best,p,old.p,old.r);
                triangle(best,p,old.q,old.r);
            }
        }
    }
    return best;
}
FN D vertex(int i,const Vec* X,const Vec* U){return lift(X[i])+lift(U[i]);}
FN Support support(D d,const int* a,const int* b,const Vec* X,const Vec* U){
    int l=a[0],r=b[0];
    double low=dp(d,vertex(l,X,U)),high=dp(d,vertex(r,X,U));
    #pragma unroll
    for(int j=1;j<8;j++){
        int i=a[j],k=b[j];
        double x=dp(d,vertex(i,X,U)),y=dp(d,vertex(k,X,U));
        if(x<low){low=x;l=i;}
        if(y>high){high=y;r=k;}
    }
    return Support{vertex(l,X,U)-vertex(r,X,U),l,r};
}
// Finite prescribed force resolution makes addition independent of block order.
typedef unsigned long long Bucket;
FN void transfer(Bucket* dst,Support p,D f){
    #pragma unroll
    for(int i=0;i<3;i++){
        long long q=__double2ll_rn((i==0?f.x:(i==1?f.y:f.z))*1048576.);
        atomicAdd(dst+3*p.a+i,(Bucket)q);
        atomicAdd(dst+3*p.b+i,(Bucket)(-q));
    }
}
FN double unpack(Bucket x){return double((long long)x)/1048576.;}
ENTRY guard_add(int n,Bucket* add,const int* index,Vec* f){
    int i=blockIdx.x*blockDim.x+threadIdx.x;
    if(i>=n)return;
    Bucket *r=add+3*i;
    if(r[0]|r[1]|r[2]){
        f[index[i]]=f[index[i]]+xyz(unpack(r[0]),unpack(r[1]),unpack(r[2]));
        r[0]=r[1]=r[2]=0;
    }
}

// Project onto the support direction in double precision. If the projection
// already exceeds the activation width, no force calculation is needed.
ENTRY guard_nearest(const int* used,int capacity,const int2* pairs,Vec* axis,
                    const int* cells,const Vec* X,const Vec* U,const Event* ev,
                    const Envelope* box,const float* area,float h,float pressure,
                    Bucket* sum,int* bad,const int* it,int* diag,double4* detail,int inspect,int outputStart){
    int size=min(*used,capacity);
    int start=blockIdx.x*blockDim.x+threadIdx.x;
    if(!start)atomicMax(diag+1,size);
    for(int j=start;j<size;j+=gridDim.x*blockDim.x){
        int2 pair=pairs[j];
        int a=pair.x,b=pair.y;
        if(ev[a].dead||ev[b].dead)continue;
        if(apart(box[a],box[b])>h+.001f)continue;
        D q=lift(axis[j]);
        if(sqr3(q)<1.e-20)q=D{1.,0.,0.};
        Candidate best={};
        bool ok=false;
        for(int k=1;k<=32;k++){
            double dist=sqrt(sqr3(q));
            D n=q*(1./dist);
            Support p=support(n,cells+8*a,cells+8*b,X,U);
            double lower=dp(p.r,n);
            if(lower>=double(h)){
                ok=true;
                axis[j]=xyz(n.x,n.y,n.z);
                break;
            }
            if(best.count && dist-lower<=1.e-7 && lower>.0005 && lower<=dist+1.e-8){
                ok=true;
                axis[j]=xyz(n.x,n.y,n.z);
                double close=fmax(0.,double(h)-dist);
                double force=double(pressure)*fminf(area[a],area[b])*close;
                D total=n*force;
                transfer(sum,best.p,total*best.w0);
                if(best.count>=2)transfer(sum,best.q,total*best.w1);
                if(best.count==3)transfer(sum,best.r,total*best.w2);
                // Discrete gap in millionths of a mm, conservatively truncated.
                atomicMin(diag+2,int(floor((lower-1.e-9)*1.e6)));
                atomicMax(diag+3,int(ceil(force)));
                atomicMax(diag+4,k);
                atomicMin(diag+5,*it);
                atomicMax(diag+6,*it);
                int kpin=(b>=outputStart);
                atomicMin(diag+7+kpin,int(floor((lower-1.e-9)*1.e6)));
                atomicMin(diag+9+kpin,*it);
                atomicMax(diag+11+kpin,*it);
                atomicMax(diag+13+kpin,int(ceil(force)));
                if(inspect)detail[j]=make_double4(dist,lower,force,.5*force*close);
                break;
            }
            best=descend(p,best);
            q=best.nearest;
            if(best.d2<=2.5e-7||!isfinite(best.d2)){
                fail_guard(8,bad,*it,diag);
                ok=true;
                break;
            }
        }
        if(!ok)fail_guard(16,bad,*it,diag);
    }
}
