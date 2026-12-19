"""Encode and inspect the private clean master and the captioned viewing copy."""
import argparse
import json
from pathlib import Path
import subprocess

from PIL import Image

from .titles import CACHE, Titles
from .tracking import FPS, COUNT, SECONDS


# Pin both the limited-range transform and the encoded VUI parameters.
# A command-line color tag alone can be overridden by the final filter.
VIDEO_FORMAT=('scale=out_color_matrix=bt709:out_range=limited,format=yuv420p,'
              'setparams=range=limited:color_primaries=bt709:color_trc=bt709:colorspace=bt709')


def validate(path,width=3840,frames=COUNT,sound=True,decode=True):
    cmd=['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(path)]
    meta=json.loads(subprocess.check_output(cmd))
    v=meta['streams'][0]
    assert v['codec_name']=='h264' and int(v['nb_frames'])==frames
    assert v['width']==width and v['height']==width*9//16
    assert v['r_frame_rate']==f'{FPS}/1' and v['pix_fmt']=='yuv420p'
    assert v['color_space']=='bt709' and abs(float(v['duration'])-frames/FPS)<.001
    if width==3840:
        assert v.get('color_primaries')==v.get('color_transfer')=='bt709'
        assert v.get('color_range')=='tv'
    assert len(meta['streams'])==1+int(sound)
    if sound:
        a=meta['streams'][1]
        assert a['codec_name']=='aac' and a['channels']==2 and a['sample_rate']=='48000'
        assert abs(float(a['duration'])-frames/FPS)<.035
    if decode:
        subprocess.run(['ffmpeg','-hide_banner','-nostdin','-v','error','-xerror','-threads','3',
                        '-i',str(path),'-f','null','-'],check=True)
    print('checked',path,frames,width,path.stat().st_size,'bytes',flush=True)


def encode(directory,out,*,clean=False,step=1,crf=16,threads=5,count=COUNT,overlay=Titles,audio=CACHE/'score.wav'):
    width=None
    expected=range(0,count,step)
    for j in expected:
        path=directory/f'{j:04}.png'
        with Image.open(path) as pic:
            if width is None:width=pic.width
            assert (width,width*9//16)==pic.size and pic.format=='PNG'
            pic.verify()
    assert count%step==0 and FPS%step==0 and (step>1 or width==3840)
    assert (directory/'signature.txt').is_file()
    cmd=['ffmpeg','-hide_banner','-nostdin','-v','warning','-y','-threads','3',
         '-filter_complex_threads','2']
    if step>1:
        lst=directory/'samples.txt'
        lst.write_text(''.join("file '%04d.png'\nduration %.9f\n"%(j,step/FPS) for j in expected),
                       encoding='ascii',newline='\n')
        cmd+=['-f','concat','-safe','1','-i',str(lst)]
    else:
        cmd+=['-framerate',str(FPS),'-start_number','0','-i',str(directory/'%04d.png')]
    resize=VIDEO_FORMAT
    if clean:cmd+=['-vf',resize,'-an']
    else:
        titles=overlay(width)
        cmd+=['-f','rawvideo','-pixel_format','rgba','-video_size',f'{width}x{width*9//16}',
              '-framerate',str(FPS),'-i','pipe:0','-i',str(audio)]
        use=f'[0:v]fps={FPS},tpad=stop_mode=clone:stop_duration=1[clip];[clip]' if step>1 else '[0:v]'
        cmd+=['-filter_complex',use+'[1:v]overlay=format=rgb:shortest=1,'+resize+'[view]',
              '-map','[view]','-map','2:a:0','-c:a','aac','-b:a','224k','-ar','48000']
    tmp=out.with_suffix('.tmp.mp4')
    cmd+=['-c:v','libx264','-crf',str(crf),'-preset','medium','-threads',str(threads),
          '-r',str(FPS),'-g','48','-color_trc','bt709','-colorspace','bt709','-color_primaries','bt709',
          '-movflags','+faststart','-t',str(count/FPS),'-map_metadata','-1',str(tmp)]
    with subprocess.Popen(cmd,stdin=subprocess.DEVNULL if clean else subprocess.PIPE) as proc:
        if not clean:
            for frame in range(count):
                proc.stdin.write(titles(frame).tobytes())
                if frame%120==0:print('composite',frame,flush=True)
            proc.stdin.close()
        if proc.wait()!=0:raise RuntimeError('encode failed')
    validate(tmp,width,count,not clean)
    tmp.replace(out)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--folder',default='master')
    cli.add_argument('--step',type=int,choices=[1,12],default=1)
    cli.add_argument('--clean',action='store_true')
    cli.add_argument('--threads',type=int,default=5)
    cli.add_argument('--crf',type=int,default=16)
    a=cli.parse_args()
    if a.clean and a.step!=1:raise ValueError('Clean master requires all frames')
    name='camera-check.mp4' if a.step>1 else ('pedal-clean-4k.mp4' if a.clean else 'pedal-film-4k.mp4')
    encode(CACHE/a.folder,CACHE/name,clean=a.clean,step=a.step,crf=a.crf,threads=a.threads)
