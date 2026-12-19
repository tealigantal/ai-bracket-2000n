// Refine the integration over existing bore faces. Scatter compressed forces
// to the four bore corners and to the eight curve interpolation nodes.
FN Vec sample_point(int4 e,float4 w,const Link* links,const Vec* X,const Vec* U){
    int b=links[e.x].a,c=links[e.y].a,d=links[e.z].a,k=links[e.w].a;
    return (X[b]+U[b])*w.x+(X[c]+U[c])*w.y+(X[d]+U[d])*w.z+(X[k]+U[k])*w.w;
}
ENTRY dense_search(int size,int nr,int nq,const Link* links,const Vec* X,const Vec* U,
                   const Event* ev,const ArcPatch* patches,const int4* corners,const float4* basis4,
                   const int4* support,const float2* parameter,int* choice,float4* weights,
                   Vec* load,float2* monitor,int* bad,const int* it){
    int i=blockIdx.x,thread=threadIdx.x,first=(i>=size/2)?nq:0;
    int4 p=support[i];
    int liveCount=(!ev[p.x].dead)+(p.y>=0&&!ev[p.y].dead)+(p.z>=0&&!ev[p.z].dead)
                  +(p.w>=0&&!ev[p.w].dead);
    float2 spec=parameter[i];
    float h=spec.y;
    Vec a=sample_point(corners[i],basis4[i],links,X,U);
    float best=h*h;
    int key=-1;
    if(liveCount)for(int k=thread;k<nq;k+=128){
        int j=k+first;
        Vec d=hi3(patches[j].lo-a,a-patches[j].hi);
        if(fmaxf(fmaxf(d.x,d.y),d.z)>h+.0001f)continue;
        float t;
        Vec r=project(patches[j].low,patches[j].high,a,t).r;
        choose(best,key,dot(r,r),j);
    }
    __shared__ float sd[4];
    __shared__ int sk[4];
    minimum32(best,key);
    if((thread&31)==0){sd[thread>>5]=best;sk[thread>>5]=key;}
    __syncthreads();
    if(thread>=32)return;
    best=(thread<4)?sd[thread]:h*h;
    key=(thread<4)?sk[thread]:-1;
    minimum32(best,key);
    if(thread)return;
    Vec fa=zero();
    float gap=0.f,k=spec.x*liveCount;
    if(key>=0){
        int loc=key-first;
        float t;
        Hit r=project(patches[key].low,patches[key].high,a,t);
        float d=mag(r.r);
        Vec n=cross(r.b,r.a);
        float residual=fabsf(dot(r.a,r.r));
        if(d<.001f||!isfinite(d)||loc<nr||loc>=nq-nr||dot(n,n)<1.e-12f||
           dot(n,r.r)>1.e-5f*mag(n)||residual>.0005f*mag(r.a)){
            atomicCAS(bad,0,*it);
        }else{
            gap=fmaxf(0.f,h-d);
            fa=r.r*(-k*gap/d);
        }
        weights[2*i]=basis(t,1.f-r.v);
        weights[2*i+1]=basis(t,r.v);
    }
    choice[i]=key;
    load[i]=fa;
    monitor[i]=make_float2(gap,.5f*k*gap*gap);
}
ENTRY dense_bore(int count,int ns,const Link* links,const Vec* X,const Vec* U,
                 const Span* star,const int* edges,const Event* ev,Vec* f,float4* watch,float* axial,
                 const int* back,const float* share,const Vec* load,const float2* monitor){
    int i=blockIdx.x*blockDim.x+threadIdx.x;
    if(i>=count)return;
    Vec fa=zero();
    float gap=0.f,energy=0.f;
    for(int j=9*i;j<9*i+9;j++){
        int k=back[j];
        if(k<0)break;
        float2 z=monitor[k];
        fa=fa+load[k]*share[j];
        gap=fmaxf(gap,z.x);
        energy+=z.y*share[j];
    }
    f[ns+3*i]=fa;
    f[ns+3*i+2]=zero();
    Link e=links[i];
    axial[i]=U[e.a].y-U[e.b].y;
    Vec p=relpt(e.a,e.c,X,U),b=relpt(e.b,e.c,X,U);
    p.y=0.f;b.y=0.f;
    float slip=mag(p*(1.f/fmaxf(mag(p),1.e-8f))-b*(1.f/fmaxf(mag(b),1.e-8f)));
    watch[i]=make_float4(gap,slip,live(e.a,star,edges,ns,ev)?1.f:0.f,energy);
}
ENTRY dense_pin(int count,int ns,int nlinks,int size,const int4* ids,const int* choice,
                const float4* weights,const Vec* load,Vec* f){
    int i=blockIdx.x*blockDim.x+threadIdx.x;
    if(i>=3*count)return;
    int start=(i<count)?(i>=count/2?size/2:0):(i>=2*count?size/2:0);
    Vec total=zero();
    for(int j=start;j<start+size/2;j++){
        int k=choice[j];
        if(k<0)continue;
        #pragma unroll
        for(int r=0;r<2;r++){
            int4 q=ids[2*k+r];
            if(i!=q.x&&i!=q.y&&i!=q.z&&i!=q.w)continue;
            float4 w=weights[2*j+r];
            float s=(i==q.x)?w.x:((i==q.y)?w.y:((i==q.z)?w.z:w.w));
            total=total-load[j]*s;
        }
    }
    int out=(i<count)?(ns+3*i+1):(ns+3*nlinks+i-count);
    f[out]=total;
}
