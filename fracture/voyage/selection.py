"""Render a small set independently, then compare it to the production sequence."""
import argparse
from hashlib import sha256
import json
from PIL import Image
import numpy as np

from .labels import Labels
from .readings import OUT,FOLDER,signature
from .shoot import frame,Raster

IDS=[84,576,1014,1360,1884,2320,2558,2736,2980,3140,3324,3564]
MARKS=OUT/'checks.json'


def digest(image):
    return sha256(image.tobytes()).hexdigest()


def run(folder):
    producer=Raster(3840,2)
    layer=Labels(3840)
    sheet=Image.new('RGB',(2408,1812),(6,16,23))
    records={}
    for j,i in enumerate(IDS):
        rgb,_=frame(producer,i,4)
        p=folder/f'{i:04d}.png'
        if p.exists():
            with Image.open(p) as image:assert np.array_equal(image,rgb)
        records[str(i)]=digest(rgb)
        image=Image.alpha_composite(Image.fromarray(rgb).convert('RGBA'),layer(i))
        small=image.convert('RGB').resize((800,450),Image.Resampling.LANCZOS)
        sheet.paste(small,(804*(j%3),454*(j//3)))
        print('Independent frame',i,flush=True)
    MARKS.write_text(json.dumps(records),encoding='utf8')
    sheet.save(FOLDER/'passage.png',compress_level=8)


def verify(folder):
    data=json.loads(MARKS.read_text(encoding='utf8'))
    assert sorted(map(int,data))==IDS
    for j in IDS:
        with Image.open(folder/f'{j:04d}.png') as im:
            assert im.mode=='RGB' and im.size==(3840,2160)
            assert data[str(j)]==digest(im)
    print('The twelve selected frames match the full sequence')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    opt=parser.parse_args()
    folder=OUT/'master'
    if (folder/'signature.txt').exists():assert (folder/'signature.txt').read_text().strip()==signature(3840,4)
    if opt.check:verify(folder)
    else:run(folder)
