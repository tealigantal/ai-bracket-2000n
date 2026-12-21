"""Four entries on one ruler, distinguishing an event from an observation limit."""
import argparse
import csv
import io
import json
from pathlib import Path

from fracture.evidence import load
from fracture.ramp_guide import NAMES,LABEL,STOPS,PARTS,tear
from fracture.reach import ROOT,sustained
from fracture import near

HERE=Path(__file__).parent
OUT=ROOT/'limits'
FOLDERS={2:ROOT,3:ROOT/'fine',4:ROOT/'fourth'}
PROGRAMS={2:('beyondRise','beyond15'),3:('throughG3','waitG3'),4:('throughG4','waitG4')}
KINDS=('loss','tear','release','confirm','arm')
CAPS=(0,14500,14750,15000)


def station(item,cap):
    ev=item['events']
    assert item['case']==ev['case'] and item['name']==ev['name']
    assert ev['offset_mm']==0 and ev['rate_N_ms']==200 and ev['grid'] in FOLDERS
    assert (ev['cap_N'],ev['hold_ms'])==((cap,60) if cap else (20000,12))
    start=(cap/200+6) if cap else 0.
    usable=item['eligible']
    row=dict(case=item['case'],name=ev['name'],grid=ev['grid'],cap_N=cap,
             unit='ms' if cap else 'kN',used=int(usable),stop=ev['status'],
             end='',end_ms='',last_batch_ms='',last_shoe_mm='',parts='',lost_pin_cells='',
             first_gap_mm='',next_gap_mm='',batch_ms='',snapshots='')
    end=ev['accepted_until_ms']
    def scale(frame):
        return round(frame['time_ms']-start if cap else frame['force_N']/1000,7)
    fields={key:None for key in KINDS}
    if usable:
        assert not ev['numerically_censored'] and end>=start and end>=12
        f=item['first_sustained']
        assert f==sustained(item['frames'])
        repeat=None
        if f:
            j=item['frames'].index(f)
            repeat=item['frames'][j+1]
            assert f['step']<repeat['step']<=ev['last_complete']['step']
            assert f['plane']['lower_mm']>0 and repeat['plane']['lower_mm']>0
            row.update(lost_pin_cells=f['lost_pin_cells'],first_gap_mm=f['plane']['lower_mm'],
                       next_gap_mm=repeat['plane']['lower_mm'],batch_ms=round(repeat['time_ms']-f['time_ms'],6))
        row.update(end=round(end-start if cap else min((end-6)/5,20),7),
                   end_ms=end,snapshots=len(item['frames']),last_batch_ms=ev['last_complete']['time_ms'],
                   last_shoe_mm=ev['last_complete']['shoe_mm'],parts='+'.join(ev['first_parts']))
        fields.update(loss=ev['first_loss'],tear=tear(ev),release=f,confirm=repeat,arm=ev['paths']['arm_span'])
    for key,frame in fields.items():
        if frame:
            assert frame['time_ms']<=end+1.e-6 and 0<frame['step']<=ev['accepted_to_step']
            if cap:assert frame['time_ms']>=start and frame['force_N']==cap
            assert scale(frame)<=row['end']+1.e-6
        row[key]=scale(frame) if frame else ''
        for field in ('step','time_ms','force_N','shoe_mm'):
            row[key+'_'+field]=frame[field] if frame else ''
    return row


def assemble():
    source={g:load(folder/'summary.json') for g,folder in FOLDERS.items() if (folder/'summary.json').exists()}
    extra=load(near.ROOT/'summary.json') if (near.ROOT/'summary.json').exists() else []
    levels={r['events']['grid'] for r in extra}
    assert levels in (set(),{3},{3,4}) and levels<=source.keys()
    available={(r['events']['grid'],r['events']['cap_N']) for r in extra}
    short=4 in levels and (4,14750) not in available
    assert available==set(near.groups(sorted(levels),short))
    cases=[x for group in source.values() for x in group]+extra
    index={(x['name'],x['law']):x for x in cases}
    assert len(index)==len(cases)
    rows=[]
    for cap in CAPS:
        for n in NAMES:
            for g in source:
                if cap in (0,15000):
                    key=PROGRAMS[g][int(cap>0)]
                elif g==2:key='beyond'+str(cap)
                elif (g,cap) in available:key=near.driver.label(g,cap)
                else:continue
                x=index[n,key]
                assert g==x['events']['grid']
                rows.append(station(x,cap))
    assert len(rows)==len(cases)==len({r['case'] for r in rows})
    lower=ROOT/'lower'/'summary.json'
    if lower.exists():
        from fracture import anchors
        extra=[station(x,anchors.driver.CAP) for x in anchors.lower(load(lower))]
        k=next(i for i,x in enumerate(rows) if x['cap_N']>0)
        rows[k:k]=extra
    assert len(rows)==len({r['case'] for r in rows})
    return rows


def table(rows):
    s=io.StringIO()
    w=csv.DictWriter(s,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return s.getvalue()


def page(rows):
    obj=dict(rows=rows,names=list(NAMES),labels=LABEL,stops=STOPS,parts=PARTS)
    html=(HERE/'event_chart.html').read_text(encoding='utf8')
    code=(HERE/'event_chart.js').read_text(encoding='utf8')
    assert html.count('<!--DATA-->')==html.count('<!--CODE-->')==1
    data=json.dumps(obj,separators=(',',':'),ensure_ascii=False,allow_nan=False)
    assert '</' not in data
    btn='<button data-cap="14250">14.25 kN</button>' if any(r['cap_N']==14250 for r in rows) else ''
    return html.replace('<!--LOWER-->',btn).replace('<!--DATA-->',data).replace('<!--CODE-->',code.strip())


def build(write=False,folder=OUT):
    rows=assemble()
    if write:folder.mkdir(exist_ok=True,parents=True)
    for p,s in ((folder/'events.csv',table(rows)),(folder/'chart.html',page(rows))):
        if write:p.write_text(s,encoding='utf8',newline='\n')
        assert p.read_text(encoding='utf8')==s
    print(len(rows),'records,',sum(bool(r['release']) for r in rows),'sustained separations,',
          sum(bool(r['arm']) for r in rows),'arm breaks')


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--write',action='store_true')
    cli.add_argument('--draft',action='store_true')
    a=cli.parse_args()
    build(a.write or a.draft,Path('work/portal/limits') if a.draft else OUT)
