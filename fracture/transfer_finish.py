"""Composite the guarded two-gauge shot from full-size frames or sampled previews."""
import argparse
from .transfer import CACHE,NAME,COUNT,verify
from .transfer_titles import overlays,verify as check_cues
from .transfer_audio import TRACK
from .finish import encode


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--clean',action='store_true')
    parser.add_argument('--draft',action='store_true')
    parser.add_argument('--threads',type=int,default=5)
    cfg=parser.parse_args()
    if cfg.clean and cfg.draft:raise ValueError('Full-resolution frames required')
    verify()
    check_cues()
    dst='transfer-preview.mp4' if cfg.draft else ('pedal-transfer-clean-4k.mp4' if cfg.clean else NAME)
    encode(CACHE/('draft' if cfg.draft else 'master'),CACHE/dst,count=COUNT,overlay=overlays(),
           audio=TRACK,clean=cfg.clean,step=12 if cfg.draft else 1,threads=cfg.threads)
