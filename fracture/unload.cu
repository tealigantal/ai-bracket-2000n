// Match the original 14 kN ascent/hold, reverse the loading ramp, then remain at zero.
// As in the main force test, no spring, imposed velocity, or external restraint.
ENTRY force_ramp(int* it,int count,const Patch* patch,const Vec* u,float dt,
                 float rate,float ramp,float cap,Sample* record,int size){
    int k=threadIdx.x;
    __shared__ double sample[256];
    double z=0.;
    if(k<count){
        Patch a=patch[k];
        z=double(a.w)*u[a.node].z;
    }
    sample[k]=z;
    __syncthreads();
    for(int h=blockDim.x/2;h;h>>=1){
        if(k<h)sample[k]+=sample[k+h];
        __syncthreads();
    }
    if(k==0){
        int t=*it-1;
        double clock=double(t)*dt;
        double zero=2.*double(cap)/double(rate)+double(ramp)+60.;
        double time=fmin(clock,fmax(0.,zero-clock));
        const double pi=3.141592653589793;
        double equivalent=time>=ramp?time-.5*ramp:
                         .5*(time-ramp/pi*sin(pi*time/ramp));
        float force=float(fmin(double(cap),fmax(0.,rate*equivalent)));
        record[t%size]=Sample{float(t),float(sample[0]),force,0.f,0.f,0.f};
        *it+=1;
    }
}
