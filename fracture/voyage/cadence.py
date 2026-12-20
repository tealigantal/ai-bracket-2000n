"""Compare decoded frames against both neighbouring source images, without text."""
import argparse
import csv
from pathlib import Path
import subprocess
import numpy as np

ROOT=Path('work/cinema/voyage')
COUNT=3600
W,H=480,108


def frames(source):
    # The band from 20% to 60% of frame height contains no graphic overlay or fade.
    cmd=['ffmpeg','-hide_banner','-loglevel','error','-xerror','-nostdin','-threads','3','-filter_threads','2']
    filters=[]
    if source.is_dir():
        cmd+=['-framerate','24','-start_number','0','-i',str(source/'%04d.png')]
        filters+=['scale=out_color_matrix=bt709:out_range=limited','format=yuv420p']
    else:
        cmd+=['-i',str(source)]
    filters+=['extractplanes=y','crop=iw:ih*2/5:0:ih/5','scale=480:108:flags=area']
    cmd+=['-map','0:v:0','-an','-fps_mode','passthrough','-vf',','.join(filters),
          '-pix_fmt','gray','-threads','1','-f','rawvideo','pipe:1']
    with subprocess.Popen(cmd,stdout=subprocess.PIPE,stdin=subprocess.DEVNULL) as proc:
        for j in range(COUNT):
            data=proc.stdout.read(W*H)
            if len(data)!=W*H:raise ValueError((source,j,'missing frame'))
            yield np.frombuffer(data,dtype=np.uint8).astype(np.float32)
        assert not proc.stdout.read(1) and proc.wait()==0


def compare(raw,movie,out):
    err=lambda a,b:float(np.mean(np.abs(a-b),dtype=np.float64))
    records=[]
    l=None
    for i,img in enumerate(frames(movie)):
        match=err(img,raw[i])
        before=err(img,raw[i-1]) if i else np.nan
        after=err(img,raw[i+1]) if i<COUNT-1 else np.nan
        signal=err(img,l) if i else np.nan
        l=img
        records.append([i,match,before,after,signal])
    with out.open('w',encoding='ascii',newline='') as f:
        writer=csv.writer(f,lineterminator='\n')
        writer.writerow(['frame','mae_match','mae_previous_source','mae_next_source','mae_previous_decode'])
        for i,*values in records:
            writer.writerow([i,*['' if np.isnan(v) else f'{v:.7f}' for v in values]])
    a=np.array(records)
    margin=np.nanmin(a[:,2:4],axis=1)-a[:,1]
    assert np.all(np.isfinite(margin)) and len(records)==COUNT
    print(movie.name,'matching MAE median/max',np.median(a[:,1]).round(3),a[:,1].max().round(3),
          'closer to current',int((margin>0).sum()),'than either adjacent frame, out of',COUNT,
          'duplicates at sample scale',int((a[:,4]==0).sum()),'min margin',margin.min().round(4),flush=True)
    if (margin<=0).any():
        print('check',np.argsort(margin)[:min(12,(margin<=0).sum())].tolist(),flush=True)


def run(pilot=False,clean=False):
    out=ROOT/'qa'
    out.mkdir(parents=True,exist_ok=True)
    src=ROOT/('draft' if pilot else 'master')
    movies=['pilot.mp4'] if pilot else ['pedal-passage-4k.mp4','pedal-passage-1080p.mp4']
    if clean and not pilot:movies.append('pedal-passage-clean-4k.mp4')
    for p in movies:assert (ROOT/p).is_file()
    raw=np.empty((COUNT,W*H),dtype=np.uint8)
    for i,img in enumerate(frames(src)):
        raw[i]=img
        if (i+1)%600==0:print('source frames',i+1,flush=True)
    for p in movies:
        compare(raw,ROOT/p,out/(Path(p).stem+'-cadence.csv'))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pilot',action='store_true')
    parser.add_argument('--clean',action='store_true')
    args=parser.parse_args()
    run(args.pilot,args.clean)
