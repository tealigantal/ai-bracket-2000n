"""Direct-force flight. Reuse the validated two-stream BT.709 encoder."""
import argparse
from .force_film import CACHE,NAME,TOTAL,verify
from .force_titles import ForceTitles
from .force_audio import TRACK
from .finish import encode


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--clean',action='store_true')
    parser.add_argument('--draft',action='store_true')
    parser.add_argument('--threads',type=int,default=5)
    cfg=parser.parse_args()
    if cfg.clean and cfg.draft:raise ValueError('Full-resolution frames required')
    verify()
    dst='force-preview.mp4' if cfg.draft else ('pedal-force-clean-4k.mp4' if cfg.clean else NAME)
    encode(CACHE/('draft' if cfg.draft else 'master'),CACHE/dst,count=TOTAL,overlay=ForceTitles,
           audio=TRACK,clean=cfg.clean,step=12 if cfg.draft else 1,threads=cfg.threads)
