"""Lens response at output resolution using the 3D depth buffer from the shot."""
import cv2
import numpy as np

cv2.setNumThreads(2)
# A smooth shoulder preserves brushed-metal detail in the brightest bands.
LEVELS=np.arange(512,dtype=float)
LEVELS[LEVELS>185]=185.+70.*(-np.expm1(-(LEVELS[LEVELS>185]-185.)/70.))
LEVELS=np.rint(LEVELS).astype('u1')


def lens(rgb,z,focus,sharp=1.):
    h,w=z.shape
    scale=w/1920
    small=cv2.resize(rgb,(w//4,h//4),interpolation=cv2.INTER_AREA)
    b=cv2.subtract(small,(183,183,183))
    glow=cv2.GaussianBlur(b,(0,0),max(.8,scale*1.6))
    bloom=cv2.GaussianBlur(b,(0,0),max(1.,3.9*scale))
    glow=cv2.addWeighted(glow,.7,bloom,1.,0.)
    bright=cv2.resize(glow,(w,h),interpolation=cv2.INTER_LINEAR)
    # Circle of confusion is zero at the target. Blur is bounded for legibility.
    size=cv2.absdiff(cv2.divide(float(focus),z),1.)
    size*=float(9.2*sharp)
    sharp1=cv2.GaussianBlur(rgb,(0,0),max(.5,.60*scale))
    soft=cv2.resize(cv2.GaussianBlur(small,(0,0),max(.64,.60*scale)),(w,h))
    blur=cv2.resize(cv2.GaussianBlur(small,(0,0),max(.7,2.33*scale)),(w,h))
    first=cv2.min(1.,size*.5)
    second=cv2.min(1.,cv2.max(0.,(size-1.2)*.34))
    last=cv2.min(1.,cv2.max(0.,(size-3)*.115))
    for image,weight in [(sharp1,first),(soft,second),(blur,last)]:
        rgb=cv2.blendLinear(rgb,image,1.-weight,weight)
    combined=cv2.addWeighted(rgb,1.02,bright,.21,0.,dtype=cv2.CV_16U)
    return LEVELS[combined]
