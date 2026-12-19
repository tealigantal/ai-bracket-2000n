"""Generate optical tracking paint masks. No imported artwork, no new solid geometry."""
from pathlib import Path
import math

from PIL import Image,ImageDraw,ImageFont

DARK=239
LIGHT=18
MID=127


class Paint:
    """128 is unpainted, darker composite ink above 128, bright ink below it."""
    def __init__(self,file,width,height,ppu,at_y=None):
        self.name=file
        self.w=width
        self.h=height
        self.px=ppu
        self.origin=height/2 if at_y is None else at_y
        self.image=Image.new('L',(width*ppu,height*ppu),128)
        self.pen=ImageDraw.Draw(self.image)

    def pair(self,x,y):
        return (round((x+self.w/2)*self.px),round((y+self.origin)*self.px))

    def line(self,x,y,u,v,d=.12,col=DARK):
        self.pen.line([self.pair(x,y),self.pair(u,v)],col,width=max(1,round(d*self.px)))

    def arc(self,r,a=0,b=360,d=.11,col=DARK):
        self.pen.arc([self.pair(-r,-r),self.pair(r,r)],a,b,col,width=max(1,round(d*self.px)))

    def rect(self,x,y,w,h,col=DARK):
        self.pen.rectangle([self.pair(x-w/2,y-h/2),self.pair(x+w/2,y+h/2)],fill=col)

    def cross(self,x,y,r,width=.13,col=DARK):
        self.line(x-r,y,x+r,y,width,col)
        self.line(x,y-r,x,y+r,width,col)

    def tick(self,a,r0,r1,d=.1,col=DARK):
        u,v=math.cos(math.radians(a)),math.sin(math.radians(a))
        self.line(r0*u,r0*v,r1*u,r1*v,d,col)

    def letter(self,x,y,t,size,col=DARK,anchor='mm'):
        paths=['C:/Windows/Fonts/consolab.ttf','C:/Windows/Fonts/arialbd.ttf','DejaVuSans-Bold.ttf']
        for p in paths:
            try:
                f=ImageFont.truetype(p,round(self.px*size))
                break
            except OSError:continue
        else:f=ImageFont.load_default(size=round(size*self.px))
        self.pen.text(self.pair(x,y),t,font=f,fill=col,anchor=anchor)

    def save(self,folder):
        self.image.convert('RGB').save(folder/self.name)


def plate(folder):
    s=Paint('pad.png',112,64,24)
    for side in (-1,1):
        for k in range(-23,24):
            s.line(2*k,side*27,2*k,side*(25.22 if k%5==0 else 26.25),.14,204)
        for u in (-1,1):
            s.line(u*50,side*14,u*50,side*26,.34,238)
            s.line(u*50,side*26,u*47.5,side*26,.34,238)
            s.line(u*17,side*12.2,u*17,side*7.3,.37,22)
            s.line(u*17,side*12.2,u*12,side*12.2,.37,22)
            s.cross(u*45,side*20,1.8,.22,LIGHT)
        for k in range(-12,13):
            s.line(side*27,1.55*k,side*(29.5 if k%4==0 else 28),1.55*k,.15,202)
    s.letter(0,-18.25,'P R E S S    /    Z',3.05,23)
    s.letter(0,18.2,'30 x 20   MM',3.35,222)
    for a in [-1,1]:
        s.letter(39*a,-4.7,'+ Z' if a==1 else 'P1',3.1,217)
        s.rect(39*a,0,8,.32,225)
        for j in range(3):
            s.rect(39*a+3.2*(j-1),2.8,1.45,2.3,LIGHT if j==1 else DARK)
    for k in range(-6,7):
        s.line(-14.96,k*1.55,14.96,k*1.55,.06,154)
    for k in range(-9,10):
        s.line(k*1.55,-9.95,k*1.55,9.95,.06,154)
    s.cross(0,0,6,.28,222)
    s.arc(4.5,d=.26,col=220)
    s.arc(1.3,d=.5,col=LIGHT)
    s.save(folder)


def pin(folder):
    s=Paint('end.png',16,16,80)
    # Lathe grooves and an optical registration cross.
    for i in range(2,83):
        s.arc(i*.083,d=.015,col=144+(i%3)*2)
    s.arc(6.6,d=.14,col=247)
    s.arc(6.42,d=.08,col=43)
    s.arc(5.2,d=.13,col=247)
    for i in range(48):
        s.tick(i*7.5,5.34 if i%4==0 else 5.83,6.18,.20 if i%4==0 else .11,col=250)
    s.tick(-90,4.2,6.42,.37,46)
    for a in [0,90,180,270]:
        s.arc(3.75,a+7,a+82,.1,211)
        s.tick(a,3.43,4.17,.10,221)
    s.arc(.88,d=.09,col=238)
    s.cross(0,0,1.48,.135,251)
    s.letter(0,2.47,'P2',.88,217)
    s.save(folder)


def arm(folder):
    s=Paint('arm.png',60,300,21,75)
    for side in (-1,1):
        for k in range(4):
            s.arc(11.6+k*.18,7+(side+1)*90,72+(side+1)*90,.075,198)
        s.line(19*side,-36,19*side,36,.12,212)
        for j in range(-16,17):
            s.line(19*side,j*2,(16 if j%5==0 else 18)*side,j*2,.14,213)
        for j in (-24,24):
            s.cross(side*12,j,1.0,.14,235)
            s.line(side*12-.6,j+.6,side*12+.6,j-.6,.07,183)
    for i in range(64):
        s.tick(i*360/64,10 if i%8==0 else 10.72,11.34,.13,215)
    for a in [3,93,183,273]:
        s.arc(9.6,a,a+84,.11,30)
    for j in range(-1,2):s.rect(2.1*j,-17,1.1,1.9,34 if j==0 else 211)
    s.letter(0,17.5,'P2  /  14.2',2.4,224)
    s.letter(0,31.3,'MARK  /  A',2.1,211)
    for side in (-1,1):
        s.cross(0,47*side,1.7,.16,237)
        for j in range(8):
            s.rect(-3.5+j,41*side,.22 if j%3 else .53,1.8,198)
    for j in range(56,155,2):
        s.line(13.1,j,17 if j%10==0 else 14.5,j,.19,232)
        s.line(-13.1,j,-17 if j%10==0 else -14.5,j,.19,230)
    for j in (63,68,73):
        s.line(-4,j+2.2,0,j,.52,20)
        s.line(4,j+2.2,0,j,.52,20)
    s.letter(0,89,'S  /  12',3.2,238)
    for j in range(101,140,8):s.cross(0,j,1.68,.22,194)
    for j in (152,161):
        for i in range(8):s.rect(-7+i*2,j,.65 if i%3 else 1.3,2.6,239)
    s.letter(0,156,'ARM',3.,24)
    s.save(folder)


def generate(folder):
    for job in (plate,pin,arm):job(folder)
