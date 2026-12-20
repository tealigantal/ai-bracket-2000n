"""Check every painted caption, including its outline, without drawing the 4K image."""
from unittest.mock import patch
from PIL import Image,ImageDraw

from .labels import Labels,COUNT


def check():
    panel=Labels(3840)
    class Metrics:
        textbbox=ImageDraw.Draw(Image.new('L',(1,1))).textbbox
        pairs=0
        minimum=float('inf')
        closest=None

        def text(self,xy,value,font,anchor,stroke_width,**kw):
            box=self.textbbox(xy,value,font=font,anchor=anchor,stroke_width=stroke_width)
            x,y,u,v=box
            if not (x>=96 and u<=3774 and y>=52 and v<=2104):
                raise ValueError((frame,value,box))
            for word,(l,t,r,b) in self.listed:
                margin=max(x-r,l-u,y-b,t-v)
                self.pairs+=1
                if margin<self.minimum:
                    self.minimum=margin
                    self.closest=frame,word,value
                if margin<=0:raise ValueError((frame,word,value,margin))
            self.listed.append((value,box))

        def rectangle(self,*args,**kwargs):
            pass

    obj=Metrics()
    with patch.object(Image,'new',return_value=None),patch.object(ImageDraw,'Draw',return_value=obj), \
         patch.object(Image,'alpha_composite',return_value=None):
        for frame in range(COUNT):
            obj.listed=[]
            panel(frame)
    print('Caption pairs',obj.pairs,'minimum axis gap',obj.minimum,'px at',obj.closest)


if __name__=='__main__':
    check()
