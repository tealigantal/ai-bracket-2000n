"""Encode a locked gallery frame sequence and record both deliverables and subtitles."""
import argparse
from hashlib import sha256
import subprocess

from fracture.evidence import dump
from fracture.finish import validate,encode
from fracture.film import stream
from fracture.study_finish import downsample
from .labels import Labels
from .notes import check_cues,subtitle
from .readings import (FPS,COUNT,SECONDS,OUT,TABLE,INFO,TITLE,SMALL,MARKS,TAG,read,
                       signature,ledger,verify)
from .resonance import TRACK,save


def source():
    frames=OUT/'master'
    assert sorted(p.stem for p in frames.glob('*.png'))==[f'{i:04d}' for i in range(COUNT)]
    assert (frames/'signature.txt').read_text().strip()==signature(3840,4)
    table,stations=ledger()
    assert TABLE.read_text(encoding='utf8')==table
    check_cues(read())
    return frames,table,stations


def movie(threads,clean=False):
    frames,table,stations=source()
    if clean:
        encode(frames,OUT/'pedal-passage-clean-4k.mp4',clean=True,
               threads=threads,count=COUNT,crf=16)
        return
    save()
    (OUT/MARKS).write_text(subtitle(),encoding='utf8',newline='\n')
    encode(frames,OUT/TITLE,overlay=Labels,audio=TRACK,count=COUNT,threads=threads,crf=16)
    phone=OUT/'phone.tmp.mp4'
    downsample(OUT/TITLE,phone)
    validate(phone,1920,COUNT,True)
    phone.replace(OUT/SMALL)
    # The full-resolution master and mobile edition must use the same encoded audio.
    def audio(filename):
        cmd=['ffmpeg','-nostdin','-v','error','-xerror','-i',str(filename),
             '-map','0:a','-c:a','copy','-f','adts','-']
        return sha256(subprocess.check_output(cmd)).hexdigest()
    assert audio(OUT/TITLE)==audio(OUT/SMALL)
    assets=[]
    for name,width in [(TITLE,3840),(SMALL,1920),(MARKS,0)]:
        f=OUT/name
        item=dict(file=name,bytes=f.stat().st_size,sha256=stream(f))
        if width:item.update(width=width,height=width*9//16)
        assets.append(item)
    dump(INFO,dict(release=TAG,frames=COUNT,fps=FPS,seconds=SECONDS,
                   camera='continuous',stations=stations,assets=assets,
                   geometry_and_camera_sha256=signature(3840,4),
                   timeline_sha256=sha256(table.encode()).hexdigest(),
                   audio_sha256=audio(OUT/TITLE),
                   audio='synthesized 48 kHz stereo',video='H.264 BT.709'))
    verify()
    print('Recorded gallery movie and captions',flush=True)


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--threads',type=int,default=5)
    ap.add_argument('--clean',action='store_true',help='optional local unlabelled silent picture')
    a=ap.parse_args()
    if not 1<=a.threads<=32:raise ValueError('threads')
    movie(a.threads,a.clean)
