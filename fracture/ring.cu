// Distributed ring option. Appended to solid.cu for NVRTC. Use only for the
// second sensitivity branch. No deforming shaft centre node in the normal law.
struct Frame {
    Vec u,b,c,n;
    float inv;
};
FN Vec sum32(Vec v){
    #pragma unroll
    for(int i=16;i>=1;i/=2){
        v.x+=__shfl_down_sync(0xffffffffu,v.x,i);
        v.y+=__shfl_down_sync(0xffffffffu,v.y,i);
        v.z+=__shfl_down_sync(0xffffffffu,v.z,i);
    }
    return v;
}
FN Vec initial_unit(const Vec* X,Link e){
    Vec s=X[e.b]-X[e.c];
    return s*(1.f/mag(s));
}
// Estimate the pin station centre and the first two Fourier coefficients
// directly from its circumference. No load is put on a fictitious pilot node.
ENTRY frames(int nr,const Link* links,const Vec* X,const Vec* U,Frame* out){
    int station=blockIdx.x,k=threadIdx.x;
    Link start=links[station*nr];
    Vec u0=U[start.b];
    Vec a=zero(),b=zero(),c=zero();
    if(k<nr){
        Link e=links[station*nr+k];
        Vec w=initial_unit(X,e),v=X[e.b]-X[e.c]+(U[e.b]-u0);
        a=U[e.b]-u0;
        b=v*w.x;
        c=v*w.z;
    }
    a=sum32(a);b=sum32(b);c=sum32(c);
    if(!k){
        a=u0+a*(1.f/nr);
        b=b*(2.f/nr); c=c*(2.f/nr);
        Vec n=cross(b,c);
        float inv=1.f/mag(n);
        out[station]=Frame{a,b,c,n*inv,inv};
    }
}
FN Vec relative(int n,int centre,const Vec* X,const Vec* U,Vec mean){
    return X[n]-X[centre]+(U[n]-mean);
}
ENTRY ring_contact(int count,int nr,int ns,int nlinks,const Link* links,const int2* axis,
                    const Vec* X,const Vec* U,const Span* star,const int* edges,const Event* ev,
                    Vec* f,float4* watch,int2* pick,Vec* pair,float* axial,int* bad,const int* it,
                    const Frame* frame,Vec* loads){
    int i=blockIdx.x*blockDim.x+threadIdx.x;
    if(i>=count)return;
    int base=i-i%nr,j=i-base;
    Link e=links[i];
    Frame ring=frame[i/nr];
    Vec N=ring.n,mean=ring.u;
    Vec A=relative(e.a,e.c,X,U,mean);
    axial[i]=dot(A,N);
    Vec a=planar(A,N);
    float ra=mag(a);
    Vec na=a*(1.f/ra);
    Vec orig=planar(relative(e.b,e.c,X,U,mean),N);
    float slip=mag(na-orig*(1.f/mag(orig)));
    Vec B=zero(),C=zero();
    float d0=0.f,d1=0.f;
    int j0=0,j1=0;
    bool found=false;
    for(int h=0;h<nr;h++){
        int next=(j+1)%nr;
        j0=links[base+j].b;j1=links[base+next].b;
        B=relative(j0,e.c,X,U,mean);C=relative(j1,e.c,X,U,mean);
        d0=dot(N,cross(B,A));d1=-dot(N,cross(C,A));
        if(d0>=-1.e-5f&&d1>=-1.e-5f&&d0+d1>1.e-5f){found=true;break;}
        j=(d0<0.f&&d1>0.f)?(j+nr-1)%nr:next;
    }
    // A lost master surface invalidates this frame. Do not bridge a gap.
    if(!found||!isfinite(ring.inv)||!live(e.b,star,edges,ns,ev))atomicCAS(bad,0,*it);
    bool use=found&&live(e.a,star,edges,ns,ev);
    Vec fa=zero(),fb=zero(),fc=zero(),fd=zero();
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
            fd=planar(dn,N)*(t*ring.inv);
        }
    }
    f[ns+3*i]=fa;
    // Leave old centre and tangent slots empty to retain the same assembly map.
    f[ns+3*i+2]=zero();
    f[ns+3*nlinks+2*i]=zero();
    f[ns+3*nlinks+2*i+1]=zero();
    loads[2*i]=(fa+fb+fc)*(-1.f);
    loads[2*i+1]=fd;
    pick[i]=make_int2(base+j,base+(j+1)%nr);
    pair[2*i]=fb;pair[2*i+1]=fc;
    watch[i]=make_float4(gap,slip,found?(use?1.f:0.f):-1.f,.5f*e.k*gap*gap);
}
// Differentiate the mean centre and normal b x c. The station moment and
// resultant act on the physical rim, not the two adjacent axial centre nodes.
ENTRY ring_gather(int count,int nr,int ns,const int2* pick,const Vec* pair,Vec* f,
                   const Link* links,const Vec* X,const Frame* frame,const Vec* loads){
    int i=blockIdx.x*blockDim.x+threadIdx.x;
    if(i>=count)return;
    int base=i-i%nr;
    Vec a=zero(),centre=zero(),dir=zero();
    for(int k=base;k<base+nr;k++){
        if(pick[k].x==i)a=a+pair[2*k];
        if(pick[k].y==i)a=a+pair[2*k+1];
        centre=centre+loads[2*k];
        dir=dir+loads[2*k+1];
    }
    Frame r=frame[i/nr];
    Vec w=initial_unit(X,links[i]);
    Vec tilt=cross(r.c,dir)*w.x+cross(dir,r.b)*w.z;
    f[ns+3*i+1]=a+(centre+tilt*2.f)*(1.f/nr);
}
