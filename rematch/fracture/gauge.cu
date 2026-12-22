// Symmetry planes and a common axial displacement at the remote end of the
// rectangular gauge. The bulk response is the unmodified brick kernel.
ENTRY tension(int nn,int* it,const Span* star,const int* edges,const Vec* f,
              const float* mass,const int* bc,Vec* U,Vec* V,Vec* err,
              float dt,float speed,float ramp,float* load){
    int i=blockIdx.x*blockDim.x+threadIdx.x;
    if(i>=nn)return;
    Vec force=gather(i,star,edges,f);
    int k=bc[i];
    float visc=.08f;
    Vec v=V[i]+(force*(1.f/mass[i])-V[i]*visc)*(dt/(1.f+.5f*visc*dt));
    if(k&1)v.x=0;
    if(k&2)v.y=0;
    if(k&4){
        atomicAdd(load,force.z);
        v.z=0;
    }
    if(k&8){
        float t=(*it-.5f)*dt;
        v.z=.25f*speed*(1.f-cosf(3.141592654f*fminf(1.f,t/ramp)));
        atomicAdd(load+1,-force.z);
    }
    Vec inc=v*dt-err[i],now=U[i]+inc;
    err[i]=(now-U[i])-inc;
    U[i]=now;V[i]=v;
}
ENTRY next_step(int* it){if(!threadIdx.x)++*it;}
