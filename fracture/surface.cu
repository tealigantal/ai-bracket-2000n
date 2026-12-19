// Appended to solid.cu. All coordinates in this search are relative to the
// current slave point. Reference and displacement differences are taken first.
FN Vec relpt(int b,int a,const Vec* X,const Vec* U){
    return (X[b]-X[a])+(U[b]-U[a]);
}
FN float edge_fraction(Vec a,Vec b){
    Vec d=b-a;
    return fmaxf(0.f,fminf(1.f,-dot(a,d)/fmaxf(dot(d,d),1.e-20f)));
}
FN Vec weights3(Vec a,Vec b,Vec c){
    Vec u=b-a,v=c-a,n=cross(u,v);
    float det=dot(n,n);
    if(det>1.e-16f){
        float y=dot(cross(v,a),n)/det,z=dot(cross(a,u),n)/det;
        if(y>=0.f&&z>=0.f&&y+z<=1.f)return xyz(1.f-y-z,y,z);
    }
    float i=edge_fraction(a,b),j=edge_fraction(b,c),k=edge_fraction(c,a);
    Vec p=a+(b-a)*i,q=b+(c-b)*j,r=c+(a-c)*k;
    float aa=dot(p,p),bb=dot(q,q),cc=dot(r,r);
    if(aa<=bb&&aa<=cc)return xyz(1.f-i,i,0);
    return bb<=cc?xyz(0,1.f-j,j):xyz(k,0,1.f-k);
}
FN float d2(Vec a,Vec b,Vec c){
    Vec s=weights3(a,b,c);
    Vec p=a*s.x+b*s.y+c*s.z;
    return dot(p,p);
}
FN bool outside(float a,float b,float c,float d,float h){
    return fminf(fminf(a,b),fminf(c,d))>h||fmaxf(fmaxf(a,b),fmaxf(c,d))<-h;
}
FN void choose(float &d,int &key,float d1,int k1){
    if(d1<d||(d1==d&&k1<key)){d=d1;key=k1;}
}
FN void minimum32(float &d,int &k){
    #pragma unroll
    for(int i=16;i>0;i>>=1){
        float t=__shfl_down_sync(0xffffffffu,d,i);
        int j=__shfl_down_sync(0xffffffffu,k,i);
        choose(d,k,t,j);
    }
}
// Exactly one block of 128 threads per bore node. Exhaust both the axial
// and the circumferential extent of a guarded, triangulated shaft surface.
ENTRY surface_search(int count,int nr,int ns,int nlinks,const Link* links,const int2* axis,
                  const Vec* X,const Vec* U,const Span* star,const int* edges,const Event* ev,
                  Vec* f,float4* watch,int2* pick,Vec* pair,float* axial,int* bad,const int* it,
                  int nq,const int4* faces,const int* owner,const int* ids,int4* index,Vec* weight,
                  float h){
    int i=blockIdx.x,thread=threadIdx.x;
    int first=(i>=count/2)?nq:0;
    Link e=links[i];
    float best=h*h;
    int key=-1;
    for(int k=thread;k<nq;k+=128){
        int j=k+first;
        if(ev[owner[j]].dead)atomicCAS(bad,0,*it);
        int4 q=faces[j];
        Vec a=relpt(ids[q.x],e.a,X,U),b=relpt(ids[q.y],e.a,X,U);
        Vec c=relpt(ids[q.z],e.a,X,U),d=relpt(ids[q.w],e.a,X,U);
        if(outside(a.x,b.x,c.x,d.x,h)||outside(a.y,b.y,c.y,d.y,h)||
           outside(a.z,b.z,c.z,d.z,h))continue;
        choose(best,key,d2(a,b,c),2*j);
        choose(best,key,d2(a,c,d),2*j+1);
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
    Vec fa=zero(),w=zero();
    int4 choice=make_int4(-1,-1,-1,-1);
    float gap=0.f;
    if(use&&key>=0){
        int j=key/2,loc=j-first;
        int4 q=faces[j];
        choice=make_int4(q.x,(key&1)?q.z:q.y,(key&1)?q.w:q.z,j);
        Vec a=relpt(ids[choice.x],e.a,X,U),b=relpt(ids[choice.y],e.a,X,U);
        Vec c=relpt(ids[choice.z],e.a,X,U);
        w=weights3(a,b,c);
        Vec r=a*w.x+b*w.y+c*w.z;
        float d=mag(r);
        // Stop if the search guard is reached, the shell is crossed, the
        // normal is undefined or a face has degenerated. Never apply suction.
        Vec n=cross(b-a,c-a);
        if(d<.001f||!isfinite(d)||loc<nr||loc>=nq-nr||
           dot(n,n)<1.e-12f||dot(n,r)>1.e-5f*mag(n)){
            atomicCAS(bad,0,*it);
        }else{
            gap=fmaxf(0.f,h-d);
            fa=r*(-e.k*gap/d);
        }
    }
    index[i]=choice;
    weight[i]=w;
    f[ns+3*i]=fa;
    f[ns+3*i+2]=zero();
    axial[i]=U[e.a].y-U[e.b].y;
    Vec a=relpt(e.a,e.c,X,U),b=relpt(e.b,e.c,X,U);
    a.y=0.f;b.y=0.f;
    float slip=mag(a*(1.f/fmaxf(mag(a),1.e-8f))-b*(1.f/fmaxf(mag(b),1.e-8f)));
    watch[i]=make_float4(gap,slip,use?1.f:0.f,.5f*e.k*gap*gap);
}
// A fixed gather order, including outer stations using the former tangent slots.
// Each slave force acts along the current point-to-projection line. Its opposite
// is distributed by triangle coordinates on physical pin nodes.
ENTRY surface_gather(int count,int nr,int ns,const int2* pick,const Vec* pair,Vec* f,
                    int nlinks,const int4* index,const Vec* weight){
    int i=blockIdx.x*blockDim.x+threadIdx.x;
    if(i>=3*count)return;
    int start=(i<count)?(i>=count/2?count/2:0):(i>=2*count?count/2:0);
    Vec total=zero();
    for(int j=start;j<start+count/2;j++){
        int4 ids=index[j];
        if(i!=ids.x&&i!=ids.y&&i!=ids.z)continue;
        Vec w=weight[j];
        float s=(i==ids.x)?w.x:((i==ids.y)?w.y:w.z);
        total=total-f[ns+3*j]*s;
    }
    int out=(i<count)?(ns+3*i+1):(ns+3*nlinks+i-count);
    f[out]=total;
}
