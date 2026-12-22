"""Optional lower-duty runner for a shared laptop. It only gates wall-clock time."""
import argparse
from pathlib import Path
import shutil
import subprocess
from time import perf_counter, sleep

import numpy as np

from .series import PROFILE,FOLDER,OFFICIAL,device,cases,run,source_digest


class Paced:
    """Yield after completion of a device chunk. Never alter simulation timesteps."""
    def __init__(self,g,limit):
        self.g=g
        self.duty=self.limit=limit
        self.query=shutil.which('nvidia-smi')
        self.next=0
        self.last=perf_counter()

    def __getattr__(self,key):
        return getattr(self.g,key)

    def temperature(self):
        if not self.query:return None
        try:
            t=subprocess.check_output([self.query,'-i','0','--query-gpu=temperature.gpu',
                                      '--format=csv,noheader,nounits'],text=True,timeout=5)
            return float(t.strip())
        except (OSError,ValueError,subprocess.SubprocessError):
            return None

    def sync(self):
        self.g.sync()
        now=perf_counter()
        elapsed=min(3.,now-self.last)
        if now>=self.next:
            t=self.temperature()
            while t is not None and t>=85.:
                print('Yielding shared GPU at',round(t,1),'C',flush=True)
                sleep(15.)
                t=self.temperature()
            if t is None:
                self.duty=min(.45,self.limit)
            elif t>81:
                self.duty=max(min(self.limit,.18),self.duty-.15)
            elif t<78:
                self.duty=min(self.limit,self.duty+.05)
            self.next=perf_counter()+12.
        sleep(elapsed*(1/self.duty-1))
        self.last=perf_counter()


def shared(profiles,offsets,names,duty,dest=FOLDER):
    if not (0<duty<=1):raise ValueError('duty')
    g=Paced(device(),duty)
    try:
        for key,cfg in cases(profiles,offsets,names):
            target=dest/(key+'.npz')
            if target.exists():
                with np.load(target,allow_pickle=False) as doc:
                    if doc['digest'].item()!=source_digest(cfg):
                        raise ValueError('Input mismatch: '+key)
                if key.endswith('-main') and cfg.offset>=0 and not (dest/(key+'-frames.npz')).exists():
                    raise ValueError('Missing frames: '+key)
                continue
            run(g,key,cfg,dest,key.endswith('-main') and cfg.offset>=0,1.)
    finally:
        g.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--profiles',nargs='+',choices=list(PROFILE),default=['fine'])
    parser.add_argument('--names',nargs='+',choices=list(OFFICIAL),default=list(OFFICIAL))
    parser.add_argument('--offsets',nargs='+',type=int,choices=[0,35,-35],default=[0])
    parser.add_argument('--duty',type=float,default=.62)
    parser.add_argument('--dest',type=Path,default=FOLDER)
    args=parser.parse_args()
    shared(args.profiles,args.offsets,args.names,args.duty,args.dest)
