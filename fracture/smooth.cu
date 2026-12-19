// Curved pin search. Coupled with surface.cu for the same point ordering,
// unsigned distance law, guard stations and deterministic parallel reductions.
struct Cubic {Vec a,b,c,d;};
struct ArcPatch {Cubic low,high;Vec lo,hi;};
FN Vec lo3(Vec a,Vec b){return xyz(fminf(a.x,b.x),fminf(a.y,b.y),fminf(a.z,b.z));}
FN Vec hi3(Vec a,Vec b){return xyz(fmaxf(a.x,b.x),fmaxf(a.y,b.y),fmaxf(a.z,b.z));}
FN Cubic spline4(int4 z,const int* ids,const Vec* X,const Vec* U,Vec &lo,Vec &hi){
    Vec a=X[ids[z.x]]+U[ids[z.x]],b=X[ids[z.y]]+U[ids[z.y]];
    Vec c=X[ids[z.z]]+U[ids[z.z]],d=X[ids[z.w]]+U[ids[z.w]];
    // Bounding box of the equivalent Bezier control polygon.
    Vec q0=b+(c-a)*(1.f/6),q1=c-(d-b)*(1.f/6);
    lo=lo3(lo,lo3(lo3(b,c),lo3(q0,q1)));
    hi=hi3(hi,hi3(hi3(b,c),hi3(q0,q1)));
    return Cubic{b,(c-a)*.5f,(a-b)+(c-b)*1.5f+(c-d)*.5f,
                   (d-a)*.5f+(b-c)*1.5f};
}
ENTRY smooth_patches(int size,const int4* ids4,const int* ids,const Vec* X,const Vec* U,
                     const int* owner,const Event* ev,ArcPatch* patches,int* bad,const int* it){
    int i=blockIdx.x*blockDim.x+threadIdx.x;
    if(i>=size)return;
    if(ev[owner[i]].dead)atomicCAS(bad,0,*it);
    Vec lo=xyz(1.e15f,1.e15f,1.e15f),hi=lo*(-1.f);
    Cubic a=spline4(ids4[2*i],ids,X,U,lo,hi);
    Cubic b=spline4(ids4[2*i+1],ids,X,U,lo,hi);
    patches[i]=ArcPatch{a,b,lo,hi};
}
FN Vec cubic(Cubic q,float t){return q.a+(q.b+(q.c+q.d*t)*t)*t;}
FN Vec tangent(Cubic q,float t){return q.b+(q.c*2.f+q.d*(3.f*t))*t;}
FN Vec second(Cubic q,float t){return q.c*2.f+q.d*(6.f*t);}
FN Vec blend(Vec a,Vec b,float v){return a+(b-a)*v;}
FN float unit(float v){return fmaxf(0,fminf(1,v));}
FN float4 basis(float t,float v){
    float w=1.f-t;
    return make_float4(-.5f*t*w*w*v,(1.f+t*t*(-2.5f+1.5f*t))*v,
                       t*(.5f+t*(2.f-1.5f*t))*v,-.5f*t*t*w*v);
}
struct Hit {Vec r,a,b;float v;};
FN Hit position(Cubic x,Cubic y,float t){
    Vec l=cubic(x,t),d=cubic(y,t)-l;
    float v=unit(-dot(l,d)/fmaxf(dot(d,d),1.e-15f));
    return Hit{l+d*v,blend(tangent(x,t),tangent(y,t),v),d,v};
}
FN Hit project(Cubic x,Cubic y,Vec slave,float &t){
    x.a=x.a-slave;y.a=y.a-slave;
    // Exact projection onto the axial rulings followed by safeguarded
    // iterations in the circumferential coordinate, including the two ends.
    t=.5f;
    float lo=0.f,hi=1.f;
    for(int i=0;i<8;i++){
        Hit r=position(x,y,t);
        float df=dot(r.a,r.r);
        if(fabsf(df)<1.e-7f||(t==0.f&&df>=0)||(t==1.f&&df<=0))break;
        if(df>0.f)hi=t;else lo=t;
        float d2=dot(r.a,r.a)+dot(r.r,blend(second(x,t),second(y,t),r.v));
        if(r.v>0.f&&r.v<1.f){
            float h=dot(r.a,r.b)+dot(r.r,tangent(y,t)-tangent(x,t));
            d2-=h*h/fmaxf(dot(r.b,r.b),1.e-15f);
        }
        float next=unit(t-df/fmaxf(1.e-12f,d2));
        if(next<lo||next>hi||d2<=0.f)next=.5f*(lo+hi);
        if(fabsf(t-next)<1.e-7f)break;
        t=next;
    }
    Hit r=position(x,y,t);
    Hit s=position(x,y,0.f);
    if(dot(s.r,s.r)<dot(r.r,r.r)){r=s;t=0.f;}
    s=position(x,y,1.f);
    if(dot(s.r,s.r)<dot(r.r,r.r)){r=s;t=1.f;}
    return r;
}
ENTRY smooth_search(int count,int nr,int ns,int nlinks,const Link* links,const int2* axis,
                  const Vec* X,const Vec* U,const Span* star,const int* edges,const Event* ev,
                  Vec* f,float4* watch,int2* pick,Vec* pair,float* axial,int* bad,const int* it,
                  int nq,const ArcPatch* patches,int* index,float4* weights,float h){
    int i=blockIdx.x,thread=threadIdx.x;
    int first=(i>=count/2)?nq:0;
    Link e=links[i];
    Vec a=X[e.a]+U[e.a];
    float best=h*h;
    int key=-1;
    for(int k=thread;k<nq;k+=128){
        int j=k+first;
        Vec low=patches[j].lo-a,high=a-patches[j].hi;
        Vec d=hi3(low,high);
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
    bool use=live(e.a,star,edges,ns,ev);
    Vec fa=zero();
    float gap=0.f;
    if(use&&key>=0){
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
            fa=r.r*(-e.k*gap/d);
        }
        weights[2*i]=basis(t,1.f-r.v);
        weights[2*i+1]=basis(t,r.v);
    }
    index[i]=use?key:-1;
    f[ns+3*i]=fa;
    f[ns+3*i+2]=zero();
    axial[i]=U[e.a].y-U[e.b].y;
    Vec p=relpt(e.a,e.c,X,U),b=relpt(e.b,e.c,X,U);
    p.y=0.f;b.y=0.f;
    float slip=mag(p*(1.f/fmaxf(mag(p),1.e-8f))-b*(1.f/fmaxf(mag(b),1.e-8f)));
    watch[i]=make_float4(gap,slip,use?1.f:0.f,.5f*e.k*gap*gap);
}
ENTRY smooth_gather(int count,int nr,int ns,const int2* pick,const Vec* pair,Vec* f,
                    int nlinks,const int4* stencils,const int* index,const float4* weights){
    int i=blockIdx.x*blockDim.x+threadIdx.x;
    if(i>=3*count)return;
    int start=(i<count)?(i>=count/2?count/2:0):(i>=2*count?count/2:0);
    Vec total=zero();
    for(int j=start;j<start+count/2;j++){
        int k=index[j];
        if(k<0)continue;
        #pragma unroll
        for(int r=0;r<2;r++){
            int4 ids=stencils[2*k+r];
            if(i!=ids.x&&i!=ids.y&&i!=ids.z&&i!=ids.w)continue;
            float4 w=weights[2*j+r];
            float s=(i==ids.x)?w.x:((i==ids.y)?w.y:((i==ids.z)?w.z:w.w));
            total=total-f[ns+3*j]*s;
        }
    }
    int out=(i<count)?(ns+3*i+1):(ns+3*nlinks+i-count);
    f[out]=total;
}
