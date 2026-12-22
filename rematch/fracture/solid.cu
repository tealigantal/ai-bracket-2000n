// Experimental explicit solid solver. Units mm, ms, g, MPa. Compiled with NVRTC.
#define FN __device__ __forceinline__
#define ENTRY extern "C" __global__ void
typedef float3 Vec;
FN Vec xyz(float x,float y,float z) {return make_float3(x,y,z);}
FN Vec zero() {return xyz(0,0,0);}
FN Vec operator+(Vec a, Vec b){return xyz(a.x+b.x,a.y+b.y,a.z+b.z);}
FN Vec operator-(Vec a, Vec b){return xyz(a.x-b.x,a.y-b.y,a.z-b.z);}
FN Vec operator*(Vec a,float b){return xyz(a.x*b,a.y*b,a.z*b);}
FN float dot(Vec a,Vec b){return a.x*b.x+a.y*b.y+a.z*b.z;}
FN Vec cross(Vec a,Vec b){return xyz(a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x);}
FN float mag(Vec a){return sqrtf(dot(a,a));}
FN unsigned tile(){return 0xffu<<(threadIdx.x&24);}
FN float lane(float a,int j){return __shfl_sync(tile(),a,j,8);}
FN Vec lane(Vec a,int j){return xyz(lane(a.x,j),lane(a.y,j),lane(a.z,j));}
FN float sum8(float a){
    a+=__shfl_xor_sync(tile(),a,1,8);
    a+=__shfl_xor_sync(tile(),a,2,8);
    a+=__shfl_xor_sync(tile(),a,4,8);
    return a;
}
FN Vec sign8(int i){
    return xyz(((i^(i>>1))&1)?1.f:-1.f,(i&2)?1.f:-1.f,(i&4)?1.f:-1.f);
}
FN Vec grad(Vec node,Vec gauss){
    Vec w=xyz(1+node.x*gauss.x,1+node.y*gauss.y,1+node.z*gauss.z);
    return xyz(node.x*w.y*w.z,node.y*w.z*w.x,node.z*w.x*w.y)*.125f;
}
struct Mat {Vec x,y,z;};  // columns
FN Mat columns(Vec x,Vec y,Vec z){Mat a={x,y,z};return a;}
FN Mat cof(Mat a){return columns(cross(a.y,a.z),cross(a.z,a.x),cross(a.x,a.y));}
FN Vec mv(Mat a,Vec b){return a.x*b.x+a.y*b.y+a.z*b.z;}
FN Vec row(Mat a,int i){
    if(i==0)return xyz(a.x.x,a.y.x,a.z.x);
    if(i==1)return xyz(a.x.y,a.y.y,a.z.y);
    return xyz(a.x.z,a.y.z,a.z.z);
}
FN Mat mid(Mat a,Mat b){return columns(a.x-b.x*.5f,a.y-b.y*.5f,a.z-b.z*.5f);}
FN float trace(Mat a){return a.x.x+a.y.y+a.z.z;}
FN Mat ident(float q){return columns(xyz(q,0,0),xyz(0,q,0),xyz(0,0,q));}
FN Mat add(Mat a,Mat b){return columns(a.x+b.x,a.y+b.y,a.z+b.z);}
FN Mat mul(Mat a,float c){return columns(a.x*c,a.y*c,a.z*c);}
FN Mat transpose(Mat a){return columns(row(a,0),row(a,1),row(a,2));}
FN Mat mm(Mat a,Mat b){return columns(mv(a,b.x),mv(a,b.y),mv(a,b.z));}
FN float sq(Mat a){return dot(a.x,a.x)+dot(a.y,a.y)+dot(a.z,a.z);}

struct State {
    float s11,s22,s33,s12,s23,s31,p,ep,omega,opening,eta,damage;
};
struct Metal {
    float sy,s1,s2,s3,p3,hard,onset,uf,dcrit;
};
struct Cell {
    float length;
    int mat;
};
struct Event {
    int init,dead,point,invalid;
};
// The host validates all five material IDs. Keep steel expressions unchanged.
static constexpr int ALUMINIUM=3, GFNYLON=4;

// Isotropic hardening curve, linear on each segment. The last branch continues.
FN float flow(const Metal& q,float ep,float& h){
    // The nylon tensile endpoint precedes p=.04. Its rising branch is linear.
    if(q.p3<.04f){
        if(ep<q.p3){h=(q.s3-q.sy)/q.p3;return q.sy+ep*h;}
        h=q.hard;
        return q.s3+(ep-q.p3)*h;
    }
    if(ep<.01f){h=(q.s1-q.sy)*100;return q.sy+ep*h;}
    if(ep<.04f){h=(q.s2-q.s1)/.03f;return q.s1+(ep-.01f)*h;}
    if(ep<q.p3){h=(q.s3-q.s2)/(q.p3-.04f);return q.s2+(ep-.04f)*h;}
    h=q.hard;
    return q.s3+(ep-q.p3)*h;
}

// Midpoint velocity gradient increment + Jaumann rate, with a J2 radial return.
// Damage integrals only advance in eligible stress states, with no healing.
FN Mat update(State& s,Mat L,float dil,const Metal& q,float length,int grade){
    const float G=grade==GFNYLON?9228.f/2.70f:grade==ALUMINIUM?70000.f/2.66f:210000.f/2.6f;
    const float K=grade==GFNYLON?9228.f/.90f:grade==ALUMINIUM?70000.f/1.02f:175000.f;
    Mat a=columns(xyz(s.s11,s.s12,s.s31),xyz(s.s12,s.s22,s.s23),xyz(s.s31,s.s23,s.s33));
    Mat lt=transpose(L);
    Mat w=mul(add(L,mul(lt,-1.f)),.5f);
    Mat spin=mm(w,a);
    Mat d=add(add(L,lt),ident((-2.f/3.f)*trace(L)));
    a=add(add(a,add(spin,transpose(spin))),mul(d,G));
    a=add(a,ident(-trace(a)/3.f));
    s.p+=K*dil;
    float h,sy=flow(q,s.ep,h);
    float seq2=1.5f*sq(a);
    if(seq2>sy*sy){
        float seq=sqrtf(seq2);
        float dep=(seq-sy)/(3.f*G+h);
        float newflow=flow(q,s.ep+dep,h);
        dep=fmaxf(0.f,dep+(seq-3.f*G*dep-newflow)/(3.f*G+h));
        s.ep+=dep;
        sy=flow(q,s.ep,h);
        a=mul(a,sy/seq);
        float eta=s.p/sy;
        s.eta=eta;
        if(eta>-(1.f/3.f)){
            float crit=q.onset*expf(.5f-1.5f*fminf(eta,3.f));
            float before=fmaxf(0.f,(1.f-s.omega)*crit);
            s.omega=fminf(1.f,s.omega+dep/crit);
            s.opening+=length*fmaxf(0.f,dep-before);
            s.damage=fminf(1.f,s.opening/q.uf);
        }
    }
    s.s11=a.x.x;s.s22=a.y.y;s.s33=a.z.z;
    s.s12=a.x.y;s.s23=a.y.z;s.s31=a.z.x;
    return mul(add(a,ident(s.p)),1.f-q.dcrit*s.damage);
}

// A contiguous 8-lane tile does one brick, one thread per Gauss point / vertex.
// No hourglass modes of a one-point brick. A blended mean volume change reduces
// plastic locking. B-bar is applied to stress as well as to the strain increment.
ENTRY solid(int ne,const int* it,float dt,const int* conn,const Vec* X,
            const Vec* U,const Vec* V,const float* det0,const Metal* metals,
            const Cell* cells,State* state,Event* ev,Vec* force,float* ratio,
            float local){
    int i=blockIdx.x*blockDim.x+threadIdx.x,e=i>>3,k=i&7;
    if(e>=ne)return;
    // Use only this element's lane mask, including a partial warp at the end.
    unsigned mask=0xffu<<(threadIdx.x&24);
    int gone=ev[e].dead;
    if(gone || ev[e].invalid){force[i]=zero();return;}
    int m=conn[i];
    Vec p=X[m],u=U[m],v=V[m];
    Vec r=(p-lane(p,0))+(u-lane(u,0)),du=(v-lane(v,0))*dt;
    Vec gauss=sign8(k)*.577350269189626f;
    Mat j=ident(0.f),dj=ident(0.f);
    #pragma unroll
    for(int n=1;n<8;n++){
        Vec b=grad(sign8(n),gauss),x=lane(r,n),d=lane(du,n);
        j.x=j.x+x*b.x; j.y=j.y+x*b.y; j.z=j.z+x*b.z;
        dj.x=dj.x+d*b.x;dj.y=dj.y+d*b.y;dj.z=dj.z+d*b.z;
    }
    Mat jm=mid(j,dj), cm=cof(jm);
    float dv=dot(jm.x,cm.x);
    Mat c=cof(j);
    float vol=dot(j.x,c.x);
    ratio[i]=vol/det0[i];
    Mat L=mul(mm(dj,transpose(cm)),1.f/dv);
    if(__any_sync(mask,!(vol>.04f*det0[i] && vol<4.f*det0[i] && sq(L)<.01f))){
        if(!k)ev[e].invalid=*it;
        force[i]=zero();return;
    }
    float tr=trace(L);
    float vs=sum8(dv);
    float dil=(1.f-local)*(sum8(tr*dv)/vs)+local*tr;
    State s=state[i];
    Cell q=cells[e];
    Mat stress=update(s,L,dil,metals[q.mat],q.length,q.mat);
    state[i]=s;
    bool ini=__any_sync(mask,s.omega>=1.f);
    if(ini&&!k&&!ev[e].init)ev[e].init=*it;
    unsigned cut=__ballot_sync(mask,s.damage>=1.f);
    if(cut){
        if(!k){ev[e].dead=*it;ev[e].point=(__ffs(cut)-1)&7;}
        force[i]=zero();return;
    }
    float pressure=s.p*(1.f-metals[q.mat].dcrit*s.damage);
    float pv=(1.f-local)*(sum8(pressure*vol)/sum8(vol)-pressure);
    stress=add(stress,ident(pv));
    Mat pi=mm(stress,c);
    Vec f=zero();
    #pragma unroll
    for(int n=0;n<8;n++){
        Vec b=grad(sign8(k),sign8(n)*.577350269189626f);
        f=f-lane(pi.x,n)*b.x-lane(pi.y,n)*b.y-lane(pi.z,n)*b.z;
    }
    force[i]=f;
}

struct Link {
    int a,b,c,kind;   // bore, shaft surface, shaft centre, 0 compression 1 tie 2 axial
    float k,scale;
};
struct Span {int start,end;};
FN bool live(int n,const Span* star,const int* edges,int ns,const Event* ev){
    Span s=star[n];
    for(int j=s.start;j<s.end;j++){
        int i=edges[j];
        if(i<ns&&!ev[i>>3].dead)return true;
    }
    return false;
}
FN Vec gather(int n,const Span* star,const int* edges,const Vec* f){
    Vec a=zero();
    Span s=star[n];
    for(int j=s.start;j<s.end;j++)a=a+f[edges[j]];
    return a;
}

// Frictionless concentric sleeve with updated radii. Tied cheeks and centre
// collars use the original unequal-radius extrapolation, enforced by penalty.
ENTRY contact(int count,int ns,const Link* links,const Vec* X,const Vec* U,
              const Span* star,const int* edges,const Event* ev,Vec* f,float4* watch,int start){
    int n=blockIdx.x*blockDim.x+threadIdx.x+start;
    if(n>=count)return;
    Link e=links[n];
    Vec a=zero(),b=zero();
    float gap=0.f,angle=0.f;
    bool use=live(e.a,star,edges,ns,ev)&&live(e.b,star,edges,ns,ev)&&live(e.c,star,edges,ns,ev);
    if(use){
        Vec r=U[e.a]-U[e.c],s=U[e.b]-U[e.c];
        if(e.kind==0){
            Vec r0=X[e.a]-X[e.c],s0=X[e.b]-X[e.c];
            r=r+r0;s=s+s0;
            float la=mag(r),lb=mag(s);
            gap=fmaxf(0.f,(lb-mag(s0))*e.scale-(la-mag(r0)));
            Vec na=r*(1.f/la),nb=s*(1.f/lb);
            a=na*(gap*e.k);
            b=nb*(-gap*e.k*e.scale);
            angle=mag(na-nb);
        }else{
            Vec d=r-s*e.scale;
            if(e.kind==2)d=xyz(0.f,d.y,0.f);
            a=d*(-e.k);
            b=a*(-e.scale);
            gap=mag(d);
        }
    }
    f[ns+3*n]=a;
    f[ns+3*n+1]=b;
    f[ns+3*n+2]=(a+b)*(-1.f);
    watch[n]=make_float4(gap,angle,use?1.f:0.f,.5f*e.k*gap*gap);
}

struct Sample {
    float step,disp,F,speed,body,fork;
};
struct Patch {int node;float w;};

// An equalising shoe distributes one nonnegative compressive force over the
// material patch. The crosshead follows an integrated half-cosine speed ramp.
ENTRY actuator(int* it,int count,const Patch* patch,const Vec* u,float dt,
               float speed,float ramp,float drive,Sample* record,int size){
    int k=threadIdx.x;
    __shared__ double sd[256];
    double d0=0.;
    if(k<count){
        Patch a=patch[k];
        d0=double(a.w)*u[a.node].z;
    }
    sd[k]=d0;
    __syncthreads();
    for(int h=blockDim.x/2;h;h>>=1){
        if(k<h)sd[k]+=sd[k+h];
        __syncthreads();
    }
    if(!k){
        int t=*it-1;
        double time=double(t)*dt;
        double pi=3.141592653589793;
        double x=(time>=ramp)?speed*(time-.5*ramp):
                  speed*.5*(time-ramp/pi*sin(pi*time/ramp));
        float goal=speed*.5f*(1.f-cosf(3.141592654f*fminf(1.f,(time+.5*dt)/ramp)));
        float F=drive*fmax(0.,x-sd[0]);
        record[t%size]=Sample{float(t),float(sd[0]),F,goal,0,0};
        *it+=1;
    }
}
struct Account {double iw,loss;};

// Staggered central differences. Kahan summation keeps small motion increments
// even with large translations. Accumulate internal work independently of F.
ENTRY advance(int count,const int* it,const Span* star,const int* edges,const Vec* f,
              const float* mass,const int* fix,const float* w,Vec* U,Vec* V,Vec* err,
              float dt,float visc,Sample* record,int size,Vec* last,Account* account){
    int n=blockIdx.x*blockDim.x+threadIdx.x;
    if(n>=count)return;
    Vec fi=gather(n,star,edges,f);
    Vec old=V[n];
    int bc=fix[n];
    Sample* out=record+((*it-2)%size);
    Vec a=fi;
    if(bc){
        if(bc==1)atomicAdd(&out->body,-fi.z);
        else atomicAdd(&out->fork,-fi.z);
        a.z=0.f;
        if(bc==1)a=zero();
    }
    a.z+=out->F*w[n];
    float h=dt/(1.f+.5f*dt*visc);
    Vec v=old+(a*(1.f/mass[n])-old*visc)*h;
    Vec small=v*dt-err[n],u=U[n],now=u+small;
    err[n]=(now-u)-small;
    V[n]=v;U[n]=now;
    Vec midv=(old+v)*.5f;
    Account acc=account[n];
    acc.iw-=.5*dot(fi+last[n],old)*dt;
    acc.loss+=double(mass[n])*visc*dt*dot(midv,midv);
    account[n]=acc;
    last[n]=fi;
}

// Manufactured displacement histories for independent element checks.
ENTRY prescribe(int count,int* it,const double3* path,Vec* u,Vec* v){
    int k=threadIdx.x;
    int step=*it;
    if(k<count){
        double3 p=path[(step-1)*count+k],q=path[step*count+k];
        u[k]=xyz(q.x,q.y,q.z);
        v[k]=xyz(q.x-p.x,q.y-p.y,q.z-p.z);
    }
}
ENTRY inspect(int ne,int* it,const State* a,const Vec* f,float4* track){
    int e=threadIdx.x;
    int step=*it;
    if(e<ne){
        float x=0;
        for(int n=0;n<8;n++)if(sign8(n).x>0.f)x-=f[e*8+n].x;
        State s=a[e*8];
        track[(step-1)*ne+e]=make_float4(x,s.ep,s.omega,s.damage);
    }
    __syncthreads();
    if(!e)++*it;
}

// Finite circumferential sliding. Interpolate *radial changes*, so a circular
// shaft has no polygonal clearance ripple. Forces are the negative gradient of
// the quadratic penalty energy, including sector weights and local shaft tilt.
FN Vec delta(int a,int b,const Vec* X,const Vec* U){
    return (X[a]-X[b])+(U[a]-U[b]);
}
FN Vec planar(Vec a,Vec N){return a-N*dot(a,N);}
ENTRY slide(int count,int nr,int ns,int nlinks,const Link* links,const int2* axis,
            const Vec* X,const Vec* U,const Span* star,const int* edges,const Event* ev,
            Vec* f,float4* watch,int2* pick,Vec* pair,float* axial,int* bad,const int* it){
    int i=blockIdx.x*blockDim.x+threadIdx.x;
    if(i>=count)return;
    int base=i-i%nr,j=i-base;
    Link e=links[i];
    int2 ax=axis[i];
    Vec dir=delta(ax.x,ax.y,X,U);
    float len=mag(dir);
    Vec N=dir*(1.f/len);
    Vec A=delta(e.a,e.c,X,U);
    axial[i]=dot(A,N);
    Vec a=planar(A,N);
    float ra=mag(a);
    Vec na=a*(1.f/ra);
    Vec orig=planar(delta(e.b,e.c,X,U),N);
    float slip=mag(na-orig*(1.f/mag(orig)));
    Vec B=zero(),C=zero();
    float d0=0.f,d1=0.f;
    int j0=0,j1=0;
    bool found=false;
    for(int h=0;h<nr;h++){
        int next=(j+1)%nr;
        j0=links[base+j].b;j1=links[base+next].b;
        B=delta(j0,e.c,X,U);C=delta(j1,e.c,X,U);
        d0=dot(N,cross(B,A));d1=-dot(N,cross(C,A));
        if(d0>=-1.e-5f&&d1>=-1.e-5f&&d0+d1>1.e-5f){found=true;break;}
        j=(d0<0.f&&d1>0.f)?(j+nr-1)%nr:next;
    }
    if(!found)atomicCAS(bad,0,*it);
    Vec fa=zero(),fb=zero(),fc=zero(),fd=zero();
    bool use=found&&live(e.a,star,edges,ns,ev)&&live(e.c,star,edges,ns,ev)
                     &&live(j0,star,edges,ns,ev)&&live(j1,star,edges,ns,ev)
                     &&live(ax.x,star,edges,ns,ev)&&live(ax.y,star,edges,ns,ev);
    float gap=0.f;
    if(use){
        Vec b=planar(B,N),c=planar(C,N);
        float rb=mag(b),rc=mag(c);
        float inv=1.f/(d0+d1);
        float q=d0*inv,p=1.f-q;
        float db=rb-mag(X[j0]-X[e.c]),dc=rc-mag(X[j1]-X[e.c]);
        gap=fmaxf(0.f,e.scale*(p*db+q*dc)-(ra-mag(X[e.a]-X[e.c])));
        if(gap>0.f){
            float z=e.scale*(dc-db)*inv;
            float t=-e.k*gap;
            Vec nb=b*(p*e.scale/rb),nc=c*(q*e.scale/rc);
            fa=(cross(N,B*p+C*q)*z-na)*t;
            fb=(nb+cross(A,N)*(p*z))*t;
            fc=(nc+cross(A,N)*(q*z))*t;
            Vec dn=na*dot(A,N)-nb*dot(B,N)-nc*dot(C,N)+cross(B*p+C*q,A)*z;
            fd=planar(dn,N)*(t/len);
        }
    }
    f[ns+3*i]=fa;
    f[ns+3*i+2]=(fa+fb+fc)*(-1.f);
    int last=ns+3*nlinks+2*i;
    f[last]=fd;f[last+1]=fd*(-1.f);
    pick[i]=make_int2(base+j,base+(j+1)%nr);
    pair[2*i]=fb;pair[2*i+1]=fc;
    watch[i]=make_float4(gap,slip,found?(use?1.f:0.f):-1.f,.5f*e.k*gap*gap);
}
ENTRY regroup(int count,int nr,int ns,const int2* pick,const Vec* pair,Vec* f){
    int i=blockIdx.x*blockDim.x+threadIdx.x;
    if(i>=count)return;
    int base=i-i%nr;
    Vec a=zero();
    for(int k=base;k<base+nr;k++){
        if(pick[k].x==i)a=a+pair[2*k];
        if(pick[k].y==i)a=a+pair[2*k+1];
    }
    f[ns+3*i+1]=a;
}
