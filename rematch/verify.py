"""Offline audit of the rematch only. Do not contact models or launch CCX."""
from pathlib import Path
from hashlib import sha256
import argparse,csv
from bench import read,write,OFFICIAL,entry
from mesh import Assembly
from mechanism import travel
from design import quote
from scoring import judge,ranking,verify_identity,check_job
from submissions import verify_protocol,verify_source,SOURCE,BRIEF
from history import row
from baseline import verify
from check_prices import recount
from reverse_hold import reverse
from solver import deck
from fracture.rematch_report import verify as check_ramp,pair_check,RUNS

def extract(root,name,fine=True):
    d=entry(name)
    design=read(root/name/'design.json')
    assert design['design']==d and design['bill']==quote(d) and design['fit']==travel(d)
    details=[]
    for g in (1,2,3):
        m=Assembly(d,g)
        cases=['reference','edge']
        if g<=2: cases+=['basic','stiffness','proof','centre','left','right','challenge']
        if g==2:cases+=['hold20']
        if g==3 and fine:cases+=['right']
        for c in cases:
            fn=root/name/f'{c}-{g}.json'
            z=read(fn)
            if c=='hold20':
                assert z['input_sha256']==sha256(deck(m,reverse())).hexdigest()
                for k in ['longitudinal_mm','lateral_mm']:
                    assert abs(z['summary'][k]-read(root/name/'basic-2.json')['summary'][k])<1.e-4
            else:verify_identity(m,c,z)
            if c in ('proof','stiffness','centre','left','right','challenge'):
                count=5 if c in ('proof','stiffness') else 1
                holds=[s for s in z['states'] if s['phase'].startswith('hold')]
                assert len(holds)==count and all(s['seconds']==5 for s in holds)
                assert z['states'][-1]['phase']=='reprobe' and z['states'][-1]['normal']==15
            for i,s in enumerate(z['states'],1):
                assert s['time']==sum(e['seconds'] for e in z['states'][:i])
                details.append(row(name,c,fn,root,z,i,s,d))
            errors=check_job(z)
            assert not errors,(name,c,g,errors)
    return details

def verify_all(root,save):
    verify_protocol()
    verify(root/'controls')
    for k,v in recount().items(): assert read(root/'catalogue.json')[k]==v
    log=SOURCE/'transport/qwen.json'
    if log.exists():
        old=verify_source(log,'qwen',BRIEF)
        assert old['finish']=='URLError' and not old['content'] and not old.get('returned')
    rows=[]
    for name in OFFICIAL:
        rows.extend(extract(root,name))
        print(name,judge(root,name)['status'])
    expected=ranking(root)
    assert expected==read(root/'ranking.json')
    import io
    stream=io.StringIO()
    writer=csv.DictWriter(stream,list(rows[0]),lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    file=root/'history.csv'
    if save:file.write_text(stream.getvalue(),encoding='utf8',newline='\n')
    assert file.read_text(encoding='utf8')==stream.getvalue()
    if root.resolve()==Path('results').resolve():
        a=read(root/'fracture/ramp/summary.json')
        assert set((r['name'],r['profile']) for r in a['cases'] if r['comment']=='entry')==set((n,p) for n in OFFICIAL for p in RUNS)
        for r in a['cases']:assert r==check_ramp(r['name']+'-'+r['profile'])
        for r in a['same_command']:assert r==pair_check(r['name'],r['holding'])
        assert len(a['same_command'])==8
        from milestones import values
        assert read(root/'fracture/ramp/milestones.json')==[
            values(r['name'],r['profile'],r) for r in a['cases']
            if r['name'] in OFFICIAL and r['profile'] in ('coarse','rise')]
    print('verified',len(rows),'static steps')
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--save',action='store_true')
    p.add_argument('--root',type=Path,default=Path('results'))
    a=p.parse_args()
    verify_all(a.root,a.save)
