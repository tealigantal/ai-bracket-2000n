// CPU triangle renderer for a single camera moving through the recorded mesh.
// No graphics driver, image sources or third-party renderer libraries required.
// All dimensions in mm. Camera-space depth is positive ahead of the lens.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <vector>
#include <limits>
#ifdef _WIN32
# define EXPORT extern "C" __declspec(dllexport)
#else
# define EXPORT extern "C"
#endif
namespace {
using std::max;
using std::min;
using std::abs;
using std::sqrt;
constexpr float pi=3.141592654f,nearclip=.048f;
struct P {
    float x,y,z;
    P operator+(P a)const{return {x+a.x,y+a.y,z+a.z};}
    P operator-(P a)const{return {x-a.x,y-a.y,z-a.z};}
    P operator*(float s)const{return {x*s,y*s,z*s};}
    P operator*(P s)const{return {x*s.x,y*s.y,z*s.z};}
    float dot(P a)const{return x*a.x+y*a.y+z*a.z;}
    P cross(P a)const{return {y*a.z-z*a.y,z*a.x-x*a.z,x*a.y-y*a.x};}
    float norm2()const{return dot(*this);}
    P unit()const{return *this*(1.f/sqrt(norm2()+1.e-25f));}
};
struct Vertex{P xyz,st;};
struct Quad{int a,b,c,d,mat;};
struct Tri{
    Vertex a,b,c; // xy in pixels, z inverse, st premultiplied by z
    P normal;
    float ix,jx,iy,jy;
    int x0,x1,y0,y1,mat;
};
inline float sat(float a){return min(1.f,max(0.f,a));}
inline float sq(float a){return a*a;}
inline float blend(float a,float b,float u){return a+(b-a)*u;}
inline P blend(P a,P b,float u){return a+(b-a)*u;}
inline float mod(float v,float t){return v-std::floor(v/t)*t;}
inline float line(float a,float period,float halfWidth,float aa){
    float d=abs(mod(a+period*.5f,period)-period*.5f);
    return sat((halfWidth-d)/aa+.5f)*sat(halfWidth*2/aa);
}
inline float glow(float x,float a){return a/(a+x*x);}
inline float softbox(float x,float radius,float aa){
    return sat((radius-abs(x))/aa+.5f);
}
inline float hash(int i,int j){
    uint32_t x=(uint32_t(i)*0x79148e1bu)^(uint32_t(j)*0xebc6478du);
    x^=x>>16; x*=0xed5ad4bbu; x^=x>>15; x*=0xac4c1b51u;
    return float(x>>8)*(1.f/16777216);
}
inline float noise(float u,float v){
    int i=(int)std::floor(u),j=(int)std::floor(v);
    float a=u-i,b=v-j;
    return blend(blend(hash(i,j),hash(i+1,j),a),blend(hash(i,j+1),hash(i+1,j+1),a),b)-.5f;
}
inline unsigned char tone(float a){
    if(a<196.f)return (unsigned char)max(0.f,a+.5f);
    return (unsigned char)(255.5f-59.f/(1.f+(a-196.f)*.017f));
}
static_assert(sizeof(Vertex)==6*sizeof(float) && sizeof(Quad)==5*sizeof(int),"array layout");

struct Camera {
    P eye,right,up,dir;
    float f,jx,jy;
};
struct Render{
    int w,h,threads;
    Camera cam;
    float *depth;
    std::vector<int> face;
    std::vector<Tri> mesh;
    unsigned char *rgb;
    static constexpr int th=32;
    std::vector<std::vector<int>> strips;
    Render(int W,int H,int nt,Camera v,unsigned char* p,float *z)
        :w(W),h(H),threads(nt),cam(v),depth(z),face(W*H,-1),rgb(p),strips((H+th-1)/th){}
    Vertex project(Vertex a){
        float z=1.f/a.xyz.z,k=cam.f*z;
        return {{.5f*w+k*a.xyz.x+cam.jx,.5f*h-k*a.xyz.y+cam.jy,z},a.st*z};
    }
    void add(Vertex a,Vertex b,Vertex c,P n,int mat){
        a=project(a);b=project(b);c=project(c);
        P A=a.xyz,B=b.xyz,C=c.xyz;
        int l=max(0,int(std::floor(min(A.x,min(B.x,C.x))))),r=min(w-1,int(max(A.x,max(B.x,C.x))));
        int t=max(0,int(std::floor(min(A.y,min(B.y,C.y))))),u=min(h-1,int(max(A.y,max(B.y,C.y))));
        if(r<l||u<t)return;
        P x=B-A,y=C-A;
        float det=x.x*y.y-x.y*y.x;
        if(abs(det)<1.e-7f)return;
        int id=int(mesh.size());
        mesh.push_back({a,b,c,n,y.y/det,-y.x/det,-x.y/det,x.x/det,l,r,t,u,mat});
        for(int i=t/th;i<=u/th;++i)strips[i].push_back(id);
    }
    void clip(Vertex a,Vertex b,Vertex c,P n,int mat){
        // Intersect with all five lens planes in camera space. Merely clipping
        // to z can project a wall across tens of millions of screen pixels.
        const float u=w*.51f/cam.f,v=h*.51f/cam.f;
        P planes[]={{0,0,1},{1,0,u},{-1,0,u},{0,1,v},{0,-1,v}};
        Vertex left[10]={a,b,c},right[10];
        Vertex* src=left;
        Vertex* dst=right;
        int k=3;
        for(int l=0;l<5;l++){
            int count=0;
            for(int i=0;i<k;i++){
                Vertex p=src[i],q=src[(i+1)%k];
                float dp=p.xyz.dot(planes[l])-(l?0:nearclip);
                float dq=q.xyz.dot(planes[l])-(l?0:nearclip);
                if(dp>=0.f)dst[count++]=p;
                if((dp>=0.f)!=(dq>=0.f)){
                    float t=dp/(dp-dq);
                    dst[count++]={blend(p.xyz,q.xyz,t),blend(p.st,q.st,t)};
                }
            }
            if(count<3)return;
            k=count;
            std::swap(src,dst);
        }
        for(int i=2;i<k;i++)add(src[0],src[i-1],src[i],n,mat);
    }
    void prepare(const Vertex* v,int nv,const Quad* q,int nq){
        mesh.reserve(2*nq);
        std::vector<Vertex> s(nv);
        for(int i=0;i<nv;i++){
            P d=v[i].xyz-cam.eye;
            s[i]={{d.dot(cam.right),d.dot(cam.up),d.dot(cam.dir)},v[i].st};
        }
        for(int i=0;i<nq;i++){
            Quad t=q[i];
            P a=v[t.a].xyz,b=v[t.b].xyz,c=v[t.c].xyz,d=v[t.d].xyz;
            P n=(c-a).cross(d-b);
            if(n.norm2()<1.e-20f)continue;
            if(n.dot(a-cam.eye)>0.f)n=n*(-1.f);
            n=n.unit();
            auto tri=[&](int x,int y,int z){
                Vertex A=s[x],B=s[y],C=s[z];
                if(max(A.xyz.z,max(B.xyz.z,C.xyz.z))>=nearclip)clip(A,B,C,n,t.mat);
            };
            tri(t.a,t.b,t.c);
            if(t.c!=t.d)tri(t.a,t.c,t.d);
        }
    }
    void raster(){
        int n=int(strips.size());
        #pragma omp parallel for schedule(dynamic,1) num_threads(threads)
        for(int s=0;s<n;s++){
            int top=s*th,bottom=min(top+th,h);
            std::fill(depth+top*w,depth+bottom*w,0.f);
            for(int id:strips[s]){
                const Tri& m=mesh[id];
                P o=m.a.xyz;
                float dz1=m.b.xyz.z-o.z,dz2=m.c.xyz.z-o.z;
                for(int j=max(m.y0,top);j<=min(m.y1,bottom-1);j++){
                    float y=j+.5f-o.y;
                    float u0=m.jx*y,v0=m.jy*y;
                    int k=w*j+m.x0;
                    for(int i=m.x0;i<=m.x1;i++,k++){
                        float x=i+.5f-o.x;
                        float u=m.ix*x+u0,v=m.iy*x+v0;
                        if(u<-.000002f||v<-.000002f||u+v>1.000002f)continue;
                        float z=o.z+dz1*u+dz2*v;
                        if(z>depth[k]){depth[k]=z;face[k]=id;}
                    }
                }
            }
            for(int i=top*w;i<bottom*w;i++)depth[i]=depth[i]>0?1.f/depth[i]:24000.f;
        }
    }
    float ambient(int i,int j,float z,P ray,P n)const{
        // Compare the neighbours with the tangent plane, not an image-space luminance edge.
        constexpr int dx[]={5,-3,-7,3,12,6,-13,-8,28,-21,-38,19,53,-58,-60,57};
        constexpr int dy[]={2,6,-3,-7,-5,13,8,-15,13,26,-22,-37,48,52,-43,-48};
        float scale=w/3300.f,factor=z/cam.f;
        float a=n.dot(cam.right)*factor,b=-n.dot(cam.up)*factor,c=n.dot(ray);
        float occ=0.f;
        for(int k=0;k<16;k++){
            int x=int(dx[k]*scale),y=int(dy[k]*scale);
            if(unsigned(i+x)>=unsigned(w)||unsigned(j+y)>=unsigned(h))continue;
            float d=depth[(j+y)*w+i+x]-z;
            float ortho=a*x+b*y+c*d;
            float r2=factor*factor*(x*x+y*y);
            if(ortho>.05f*factor && d*d<36.f*r2){
                float t=sat(ortho/sqrt(d*d+r2+.000001f)-.04f);
                occ+=t*min(1.f,4.f/(1.f+d*d*.018f));
            }
        }
        return max(.32f,1.f-.084f*occ);
    }
    P surface(int mat,P st,P p,P n,P v,float aa,float occ)const;
    void shade(){
        #pragma omp parallel for schedule(dynamic,4) num_threads(threads)
        for(int j=0;j<h;j++)for(int i=0;i<w;i++){
            int k=w*j+i,id=face[k];
            float z=depth[k],aa=z/cam.f;
            float x=(i+.5f-w*.5f-cam.jx)/cam.f,y=(h*.5f-j-.5f+cam.jy)/cam.f;
            P ray=cam.dir+cam.right*x+cam.up*y,cl={8,15,22};
            if(id>=0){
                const Tri &m=mesh[id];
                float a=i+.5f-m.a.xyz.x,b=j+.5f-m.a.xyz.y;
                float u=m.ix*a+m.jx*b,v=m.iy*a+m.jy*b;
                P st=(m.a.st*(1-u-v)+m.b.st*u+m.c.st*v)*z;
                float occ=ambient(i,j,z,ray,m.normal);
                cl=surface(m.mat,st,cam.eye+ray*z,m.normal,ray.unit(),aa,occ);
            }
            float vig=1.f-.33f*sq((i+.5f-w*.5f)/(.63f*w))-.31f*sq((j+.5f-h*.5f)/(.71f*h));
            cl=cl*vig;
            rgb[3*k]=tone(cl.x);rgb[3*k+1]=tone(cl.y);rgb[3*k+2]=tone(cl.z);
        }
    }
};

// Materials 0--5 are the six parts in the solver. Only a newly exposed
// shared face is assigned material 6. Etching, light and fixtures are graphics.
P Render::surface(int mat,P st,P p,P n,P v,float aa,float occ)const{
    const P bronze={232,126,36},cool={113,188,225},led={155,240,224};
    float dist2=(p-cam.eye).norm2();
    float fog=sat(dist2*2.85e-8f)*.8f;
    P haze={14,27,40};
    if(mat==9||mat==10||mat==12||mat==19){
        return blend(mat==9?P{171,253,255}:mat==10?P{255,166,62}:mat==12?led:P{220,234,241},haze,fog);
    }
    P base;
    float spec=.5f,etch=0,brush=0,grain=0,ambientLight=.18f;
    float ndv=max(.01f,abs(v.dot(n)));
    float fr=1.f-ndv;fr*=fr;fr*=fr;
    float width=max(.001f,aa*(.5f+.5f/ndv)),e=.0f;
    P refl=v-n*(2*v.dot(n));
    float diff=.31f*abs(n.y)+.11f*abs(n.z)+.22f*max(0.f,n.z)
              +.45f*max(0.f,n.dot(P{.44f,-.67f,.59f}))
              +.33f*max(0.f,n.dot(P{-.76f,.55f,.33f}));
    // The first six parts use fixed material coordinates throughout deformation.
    if(mat<7){
        float a=st.x,b=st.y,c=st.z;
        grain=noise((a+c*1.5f-b)*17.f,(b+a*.5f+c)*9.8f)*sat(.045f/width);
        brush=noise(a*.065f+b*1.51f,c*20.f+b*5.f)*sat(.11f/width)
             +.63f*noise(a*.06f,b*.71f+c*4.8f)*sat(.22f/width)
             +.44f*noise(a*.01f,b*.07f+c*.22f);
        switch(mat){
            case 0:{
                base={125,145,160};spec=1.04f;
                float rad=sqrt(sq(a-75.f)+sq(c));
                // Rulers and register marks on the side of the lever.
                if(abs(b)>5.98f){
                    float k=mod(a,10.f),size=abs(k-5)<.6f?1.95f:(k<.6f||k>9.4f?3.5f:1.f);
                    etch=.52f*sat((abs(c)-12.6f+size)/width)*sat((12.6f-abs(c))/width)
                               *line(a,1,.046f,width);
                    etch+=.42f*line(abs(c)-12.6f,180.f,.052f,width);
                    if(rad<12){
                        etch=max(etch,.49f*max(line(rad-9.6f,38,.041f,width),line(rad-10.f,38,.06f,width)));
                        if(rad<9.35f && rad>8.25f && width<.24f){
                            float r=std::atan2(c,a-75.f)*(60/pi);
                            etch=max(etch,.72f*line(r,1.f,.092f,width*2.2f)*sat((rad-8.98f+.66f*line(r,5,.15f,.1f))/width));
                        }
                    }
                }
                break;
            }
            case 1:{
                base={78,108,126};spec=.78f;
                if(c<-29.9f){
                    etch=.61f*line(a+b*.22f,6.4f,.81f,width)*sat((44.f-abs(b))/width);
                    float u=abs(a-300.f),v0=abs(b);
                    float patch=softbox(u,10.f,width)*softbox(v0,15.f,width);
                    if(patch>0){
                        float rim=1-softbox(u,9.37f,width)*softbox(v0,14.37f,width);
                        float cross=softbox(u,.11f,width)+softbox(v0,.11f,width);
                        base=blend(base,P{48,203,181},patch);
                        spec=.44f;
                        ambientLight+=.35f*patch;
                        etch=etch*(1-.87f*patch)+patch*.47f*cross;
                        base=blend(base,P{159,251,237},rim*patch);
                    }
                }
                break;
            }
            case 2:case 3:base={66,87,107};spec=.72f;break;
            case 4:case 5:{
                bool output=mat==5;
                base=output?bronze:P{93,175,172};spec=1.32f;
                float rad=sqrt(sq(a-(output?75.f:0.f))+sq(c));
                if(abs(b)>(output?14.97f:23.97f)){
                    brush=.57f*noise(rad*31,rad)*sat(.07f/width);
                    etch=.58f*max(line(rad-5.85f,20,.055f,width),line(rad-6.25f,20,.06f,width));
                    etch+=.62f*line(rad-.86f,20,.045f,width)
                        +.59f*max(line(c,20,.034f,width)*softbox(a-(output?75.f:0.f),2.1f,width),
                             line(a-(output?75.f:0.f),20,.034f,width)*softbox(c,2.1f,width));
                    if(rad<5.72f && rad>4.59f && width<.25f){
                        float r=std::atan2(c,a-(output?75.f:0.f))*(36/pi);
                        etch+=.61f*line(r,1.f,.085f,width*2.2f)*sat((rad-5.3f+.65f*line(r,6,.23f,.1f))/width);
                    }
                }
                break;
            }
            default:base={248,88,34};spec=.6f;ambientLight=.51f;
                    grain+=noise((a+c)*9,b*13)*sat(.06f/width);
        }
    }else{
        switch(mat){
            case 7:base={34,56,71};spec=.67f;break;
            case 8:base={95,120,135};spec=1.1f;break;
            case 11:base={12,21,31};spec=.17f;break;
            case 13:base={18,30,45};spec=.15f;break;
            case 14:base={102,60,28};spec=.72f;break;
            case 15:base={24,42,57};spec=.37f;break;
            case 16:base={88,111,126};spec=.43f;break;
            case 17:base={33,49,59};spec=.29f;break;
            default:base={55,76,97};spec=.62f;
        }
        float x=abs(n.y)>.7f?p.x:p.y,y=abs(n.z)>.7f?p.x:p.z;
        if(mat==13||mat==15||mat==17){
            float a=mod(x,160.f),b=mod(y,160.f);
            if(mat==17){
                etch=.55f*max(line(x,62.f,2.7f,width),line(y,62.f,2.7f,width));
                etch+=.35f*max(line(x,3.1f,.25f,width),line(y,3.1f,.25f,width));
            }else{
                etch=.67f*max(line(x,160,1.8f,width),line(y,160,1.8f,width));
                etch+=.4f*max(line(a-5,160,.5f,width),line(b-5,160,.5f,width));
                float bx=min(abs(a-12.f),abs(a-148.f)),by=min(abs(b-12.f),abs(b-148.f));
                etch+=.84f*sat((7.f-bx*bx-by*by)/(width*4.f));
                if(mat==15)etch+=.32f*line(y,8.f,.84f,width);
            }
            brush=noise(x*.04f,y*.19f)*.33f;
        }
        if(mat==8 || mat==16)brush=noise(x*.11f,y*3.7f)*sat(.2f/width);
    }
    // Broad ceiling softbox, cool key, warmer edge and narrow strips.
    float band=refl.z+.42f*refl.x-.055f;
    float l0=glow(band,.033f),l1=glow(refl.x+.17f+.45f*refl.y,.015f);
    float l2=glow(refl.z-.53f*refl.x+.38f,.006f);
    float l3=glow(refl.x-.43f*refl.y-.62f,.004f);
    float warm=glow(refl.z+.75f*refl.x-.41f,.017f);
    float specular=spec*(.30f+.68f*diff+fr)*(.86f+brush*.18f+grain*.12f);
    float gain=ambientLight+.71f*diff+brush*.079f+grain*.13f;
    float variation=.87f+.21f*glow(mod(p.y+156.f,640.f)-244.f,16600.f);
    if(mat<7){
        float hot=glow(p.x-46.f,6000.f)*glow(p.z+69.f,5800.f);
        variation*=.83f+.19f*hot;
        variation*=.98f+.18f*glow(p.x-.35f*p.z-47,225);
        if(mat==0&&abs(st.y)>5.97f){
            float r=sqrt(sq(p.x)+sq(p.z+75.f));
            float around=sat(1.2f-r*.05f);
            variation*=1.f-.32f*around;
        }
    }
    P light=P{53,80,94}*l0+P{110,138,160}*l1+P{60,117,145}*l2+P{114,169,167}*l3+
            P{123,75,42}*warm + P{60,103,132}*fr;
    if(mat==5||mat==6||mat==14)light=light*P{.98f,.57f,.28f};
    P exposed=base*gain+light*specular;
    exposed=exposed*(occ*(1-.88f*sat(etch))*variation);
    if(mat==6)exposed=exposed+P{28,4,0};
    if(mat==13) exposed=exposed+cool*(.14f*glow(p.z+150,32000));
    if(mat==15) exposed=exposed+cool*(.15f*glow(p.x-180,90000));
    return blend(exposed,haze,fog);
}
} // namespace
EXPORT int scope(int w,int h,int threads,const Camera* camera,const Vertex* v,int nv,
                 const Quad* q,int nq,unsigned char* rgb,float* depth){
    if(w<8||h<8||w>8192||h>8192||threads<1||threads>64||nv<=0||nq<=0)return -1;
    for(int i=0;i<nq;i++){
        Quad t=q[i];
        if(unsigned(t.a)>=unsigned(nv)||unsigned(t.b)>=unsigned(nv)||
           unsigned(t.c)>=unsigned(nv)||unsigned(t.d)>=unsigned(nv))return -2;
    }
    try{
        Render scene(w,h,threads,*camera,rgb,depth);
        scene.prepare(v,nv,q,nq);
        scene.raster();
        scene.shade();
        return int(scene.mesh.size());
    }catch(...){return -3;}
}

// Camera shutter. Each source pixel is reprojected in 3D using this frame's
// depth and two camera poses. Never blend two different mesh topologies.
EXPORT void expose(int w,int h,int nt,const Camera* cam,const Camera* before,const Camera* after,
                   const unsigned char* rgb,const float* depth,unsigned char* target){
    #pragma omp parallel for schedule(dynamic,4) num_threads(nt)
    for(int j=0;j<h;++j)for(int i=0;i<w;++i){
        int k=j*w+i;
        float z=depth[k];
        P pos=cam->eye+(cam->dir+cam->right*((i+.5f-w*.5f)/cam->f)+cam->up*((h*.5f-j-.5f)/cam->f))*z;
        auto at=[&](const Camera* c){
            P d=pos-c->eye;
            float scale=c->f/max(.1f,d.dot(c->dir));
            return P{d.dot(c->right)*scale,-d.dot(c->up)*scale,0};
        };
        P motion=at(after)-at(before);
        float length=sqrt(motion.norm2()),limit=w*.009f;
        int num=min(16,int(min(limit,length)*.77f));
        const unsigned char *r=rgb+3*k;
        unsigned char *out=target+3*k;
        if(num<1){out[0]=r[0];out[1]=r[1];out[2]=r[2];continue;}
        motion=motion*(min(1.f,limit/length)*(.5f/(num+.4f)));
        float a=1.f,b=r[0],g=r[1],d=r[2];
        for(int n=-num;n<=num;n++){
            if(!n)continue;
            int x=int(i+.5f+motion.x*n),y=int(j+.5f+motion.y*n);
            if(unsigned(x)>=unsigned(w)||unsigned(y)>=unsigned(h))continue;
            int l=y*w+x;
            // Suppress background bleeding at surface discontinuities.
            float weight=(1.f-.38f*sq(n/(num+.5f)))*glow((depth[l]-z)/z,.022f);
            a+=weight;
            b+=weight*rgb[3*l];g+=weight*rgb[3*l+1];d+=weight*rgb[3*l+2];
        }
        out[0]=(unsigned char)(b/a+.5f);out[1]=(unsigned char)(g/a+.5f);out[2]=(unsigned char)(d/a+.5f);
    }
}
