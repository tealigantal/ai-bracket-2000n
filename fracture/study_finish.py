"""Join the data panels and camera shots, with per-frame decoded picture checks."""
import argparse
from hashlib import sha256
import json
import subprocess

from .evidence import dump,load
from .finish import VIDEO_FORMAT,validate
from .study import (OUT,FOLDER,INFO,ASSET,SMALL,START,SECTIONS,FPS,FRAMES,TAG,SECONDS,
                    section_assets,check_ledgers,chapter_file,stream,verify)
from .study_audio import TRACK


def run(args):
    subprocess.run(['ffmpeg','-nostdin','-v','error','-xerror','-y',*map(str,args)],check=True)


def sources():
    src=section_assets()
    files={k:OUT / name for k,name in src.items()}
    for k,sub,info in [('force','force','prescribed'),('compare','','synchronized'),
                        ('transfer','transfer','transfer')]:
        p=OUT.parent/sub/src[k]
        r=load(FOLDER/(info+'.json'))
        assert r['asset']==p.name and r['bytes']==p.stat().st_size and r['sha256']==stream(p)
        files[k]=p
    return files


def probe(p,width,chapters=SECTIONS,decode=True):
    raw=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_chapters',
                                            '-show_format','-print_format','json',str(p)]))
    total=sum(x[2] for x in chapters)
    v,a,*etc=raw['streams']
    assert v['codec_name']=='h264' and v['width']==width and v['height']==width*9//16
    assert v['pix_fmt']=='yuv420p' and v['color_range']=='tv'
    assert v['color_space']==v['color_transfer']==v['color_primaries']=='bt709'
    assert v['r_frame_rate']==v['avg_frame_rate']==f'{FPS}/1'
    assert int(v['nb_frames'])==total*FPS and abs(float(v['duration'])-total)<.001
    assert a['codec_name']=='aac' and a['channels']==2 and a['sample_rate']=='48000'
    assert abs(float(a['duration'])-total)<.025 and abs(float(raw['format']['duration'])-total)<.025
    assert all(j['codec_type']=='data' and j['codec_tag_string']=='text' for j in etc)
    assert len(raw['chapters'])==len(chapters)
    t=0
    for c,(_,title,d,_) in zip(raw['chapters'],chapters,strict=True):
        assert c['tags']['title']==title and abs(float(c['start_time'])-t)<.0009
        t+=d
        assert abs(float(c['end_time'])-t)<.0009
    if decode:run(['-threads',3,'-i',p,'-map','0:v:0','-map','0:a:0','-f','null','-'])
    print('Validated chapters, tracks and duration',p.name,total,p.stat().st_size,flush=True)


def digest_frames(p,n):
    # Compare decoded YUV, not merely packet counts or container timestamps.
    cmd=['ffmpeg','-v','error','-nostdin','-xerror','-threads','3','-i',str(p),
         '-map','0:v:0','-fps_mode','passthrough','-threads','2','-c:v','rawvideo','-pix_fmt','yuv420p',
         '-hash','sha256','-f','framehash','-']
    text=subprocess.check_output(cmd).decode('ascii')
    raw=[s.split(',') for s in text.splitlines() if s.strip() and not s.startswith('#')]
    assert '#tb 0: 1/24' in text and len(raw)==n
    for i,r in enumerate(raw):
        assert int(r[2])==i and int(r[3])==1 and int(r[4])==3840*2160*3//2
    return [bytes.fromhex(row[-1].strip()) for row in raw]


def copy_parts(paths,chapters):
    folder=OUT/'tracks'
    folder.mkdir(parents=True,exist_ok=True)
    refs=[]
    for key,_,duration,_ in chapters:
        src=paths[key]
        validate(src,frames=duration*FPS,sound=key in ('force','transfer'),decode=False)
        dst=folder/(key+'.mp4')
        run(['-i',src,'-map','0:v:0','-map_metadata','-1','-map_chapters','-1','-an','-c:v','copy',
             '-video_track_timescale',12288,dst])
        refs.append("file '"+dst.name+"'")
    playlist=folder/'parts.txt'
    playlist.write_text('\n'.join(refs)+'\n',encoding='ascii',newline='\n')
    return playlist


def compose(playlist,sound,metadata,target):
    run(['-f','concat','-safe','1','-i',playlist,'-i',sound,'-f','ffmetadata','-i',metadata,
         '-map','0:v:0','-map','1:a:0','-map_chapters','2','-map_metadata','2','-c:v','copy',
         '-c:a','aac','-b:a','224k','-ar','48000','-video_track_timescale',12288,
         '-movflags','+faststart',target])


def downsample(master,small):
    vf=VIDEO_FORMAT.replace('scale=out_color','scale=1920:1080:flags=lanczos:out_color')
    run(['-threads',3,'-i',master,'-map','0:v:0','-map','0:a:0','-map_metadata','0','-map_chapters','0',
         '-filter_threads',2,'-vf',vf,'-c:v','libx264','-crf',17,'-preset','medium',
         '-threads',5,'-g',48,'-video_track_timescale',12288,'-movflags','+faststart','-c:a','copy',small])


def match(paths,chapters,movie):
    total=sum(d*FPS for _,_,d,_ in chapters)
    print('Checking decoded frames and time base',movie.name,total,flush=True)
    frames=digest_frames(movie,total)
    items=[]
    index=0
    for key,title,duration,_ in chapters:
        n=duration*FPS
        src=paths[key]
        expected=digest_frames(src,n)
        assert expected==frames[index:index+n],key
        item=dict(name=key,title=title,first=index,frames=n,source=src.name,
                  source_sha256=stream(src),decoded_frames_sha256=sha256(b''.join(expected)).hexdigest())
        print(key,n,'decoded frames matched',flush=True)
        items.append(item)
        index+=n
    assert index==total
    return items


def preflight():
    """Test the continuous design + hold sections using only completed sources."""
    selected=SECTIONS[1:3]
    assert [k for k,_,_,_ in selected]==['design','hold']
    secs=sum(c[2] for c in selected)
    paths={k:OUT/section_assets()[k] for k,_,_,_ in selected}
    playlist=copy_parts(paths,selected)
    sound=OUT/'panel-test.wav'
    run(['-ss',START['design'],'-i',TRACK,'-t',secs,'-c:a','pcm_s16le',sound])
    profile=OUT/'panel-test.ffmetadata'
    content=[';FFMETADATA1']
    off=0
    for _,label,d,_ in selected:
        content.extend(['[CHAPTER]','TIMEBASE=1/1000',f'START={off*1000}',f'END={(off+d)*1000}','title='+label])
        off+=d
    profile.write_text('\n'.join(content)+'\n',encoding='utf8',newline='\n')
    temp=OUT/'panel-test-4k.mp4'
    compose(playlist,sound,profile,temp)
    probe(temp,3840,selected)
    match(paths,selected,temp)
    small=OUT/'panel-test-1080p.mp4'
    downsample(temp,small)
    probe(small,1920,selected)
    excerpt(small,sound)


def excerpt(small,sound):
    # A short, directly playable copy with fades only at its own audio boundaries.
    tmp=OUT/'excerpt.tmp.mp4'
    run(['-i',small,'-i',sound,'-map','0:v:0','-map','1:a:0','-map_metadata','0','-map_chapters','0',
         '-c:v','copy','-c:a','aac','-b:a','224k','-af','afade=t=in:st=0:d=0.16,afade=t=out:st=37.2:d=0.8',
         '-movflags','+faststart',tmp])
    probe(tmp,1920,SECTIONS[1:3])
    target=FOLDER/'panels.mp4'
    tmp.replace(target)
    dump(target.with_suffix('.json'),dict(file=target.name,sha256=stream(target),bytes=target.stat().st_size,
        first=START['design']*FPS,stop=START['compare']*FPS,width=1920,height=1080,
        frames=(START['compare']-START['design'])*FPS,fps=FPS,timeline_sha256=check_ledgers()))


def publish():
    fingerprint=check_ledgers()
    files=sources()
    playlist=copy_parts(files,SECTIONS)
    marks=OUT/'chapters.ffmetadata'
    marks.write_text(chapter_file(),encoding='utf8',newline='\n')
    big=OUT/'study-4k.tmp.mp4'
    mobile=OUT/'study-1080p.tmp.mp4'
    compose(playlist,TRACK,marks,big)
    probe(big,3840,decode=False)
    items=match(files,SECTIONS,big)
    downsample(big,mobile)
    probe(mobile,1920)
    out=[]
    for tmp,name,w in [(big,ASSET,3840),(mobile,SMALL,1920)]:
        dst=OUT/name
        tmp.replace(dst)
        out.append(dict(file=name,width=w,height=w*9//16,bytes=dst.stat().st_size,sha256=stream(dst)))
    dump(INFO,dict(assets=out,release=TAG,frames=FRAMES,fps=FPS,seconds=SECONDS,
                   chapters=items,video='H.264 BT.709',audio='AAC 48 kHz synthesized stereo',
                   timeline_sha256=fingerprint,chapters_text_sha256=sha256(chapter_file().encode()).hexdigest()))
    verify(OUT/ASSET)
    verify(OUT/SMALL)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--preflight',action='store_true')
    task=cli.parse_args()
    if task.preflight:preflight()
    else:publish()
