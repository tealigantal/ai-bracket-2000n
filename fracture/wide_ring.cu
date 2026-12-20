// A lane owns k and, for wide rings, k+32. Reduce once in the original warp.
// Use the original first-harmonic definition and the same physical contact law.
ENTRY wide_frames(int nr,const Link* links,const Vec* X,const Vec* U,Frame* out){
    int station=blockIdx.x,k=threadIdx.x,base=station*nr;
    Vec u0=U[links[base].b];
    Vec a=zero(),b=zero(),c=zero();
    for(int j=k;j<nr;j+=32){
        Link e=links[base+j];
        Vec w=initial_unit(X,e),d=U[e.b]-u0;
        Vec v=X[e.b]-X[e.c]+d;
        a=a+d;
        b=b+v*w.x;
        c=c+v*w.z;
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
