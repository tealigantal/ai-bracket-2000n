// Same area weights as the prescribed-stroke machine. The force is now
// prescribed analytically in time. There is no spring and no velocity servo.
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
        double time=double(t)*dt;
        const double pi=3.141592653589793;
        double equivalent=time>=ramp?time-.5*ramp:
                         .5*(time-ramp/pi*sin(pi*time/ramp));
        float force=float(fmin(double(cap),fmax(0.,rate*equivalent)));
        // Spring power is intentionally zero. Work is integrated on the host
        // from the actual patch motion over *every* accepted increment.
        record[t%size]=Sample{float(t),float(sample[0]),force,0.f,0.f,0.f};
        *it+=1;
    }
}
