"""Offline evaluation. No API calls, no selection among multiple designs."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
import json
from design import BASE, parse, fit
from invite import BRIEF, PROVIDERS
from solve import reference, evaluate
from cad import write_obj
from fixture_obj import write_fixture

LABELS={'doubao':'豆包','qwen':'Qwen','deepseek':'DeepSeek','kimi':'Kimi'}


def dump(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)+'\n',
                    encoding='utf8',newline='\n')


def load(path):
    return json.loads(path.read_text(encoding='utf8'))


def submission(key,folder):
    doc=load(folder/f'{key}.json')
    retry=folder/f'{key}.retry.json'
    if retry.exists():
        from retry_empty import allowance
        expected=allowance(key,folder)
        doc=load(retry)
        if doc.get('retry_parameters')!=expected:
            raise ValueError('空答卷重取参数不匹配')
    _,host,model=PROVIDERS[key]
    if not doc.get('end'):
        raise ValueError('请求未完成')
    if (doc['endpoint']!=f'https://{host}/chat/completions' or doc['requested']!=model
            or doc['prompt_sha256']!=sha256(BRIEF.encode()).hexdigest()):
        raise ValueError('来源或题面不一致')
    if doc['finish']!='stop':
        raise ValueError('未正常交稿 · '+doc['finish'])
    d=parse(doc['content'])
    report=fit(d)
    correction=folder/f'{key}.fit.json'
    if correction.exists():
        if not report['interference']:
            raise ValueError('通过装配后禁止改稿')
        from repair import verify
        d=verify(key,d,load(correction))
        report=fit(d)
    return d,report


def process(key,folder,out):
    try:
        d,report=submission(key,folder)
    except ValueError as exc:
        return dict(name=LABELS[key],missing=str(exc))
    dump(out/'fit'/f'{key}.json',report)
    if report['interference']:
        return dict(name=LABELS[key],missing='装配干涉 · '+','.join(report['interference']))
    if not report['in_range']:
        return dict(name=LABELS[key],missing='设计尺寸不符合题面')
    write_obj(d,out/'geometry'/f'{key}.obj')
    data,fields=evaluate(d)
    data.update(design=d,assembly=report)
    dump(out/f'{key}.json',data)
    sample=dict(name=LABELS[key],title=d.get('title','双片支架'),material=d['material'],
                t=d['t'],heights=d['heights'],mass=data['mass_g'],ratio=data['nominal_ratio'],
                **{k:data[k] for k in ('tip','residual','pass','fracture')},**fields)
    print(key,sample['mass'],sample['tip'],data['failures'],data['verified'],flush=True)
    return sample


def publish(samples,out):
    rows=[{k:v for k,v in s.items() if k not in {'xy','tri','u','res','stress','fracture'}} |
          {k:s['fracture'][k] for k in ('first_damage_N','separation_N')} if 'fracture' in s else s
          for s in samples]
    dump(out/'summary.json',rows)
    dump(out/'ranking.json',[s['name'] for s in sorted((s for s in rows if s.get('pass')),
                                                       key=lambda s:(s['mass'],s['tip']))])
    js='window.SAMPLES='+json.dumps(samples,ensure_ascii=False,allow_nan=False,
                                   separators=(',',':')).replace('<','\\u003c')+';\n'
    (out/'data.js').write_text(js,encoding='utf8',newline='\n')
    html=Path('viewer.html').read_text(encoding='utf8')
    (out/'report.html').write_text(html.replace('<script src="data.js"></script>',
                                   '<script>'+js+'</script>'),encoding='utf8',newline='\n')


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--out',type=Path,default=Path('work/replay'))
    cli.add_argument('--source',type=Path,default=Path('entries'))
    args=cli.parse_args()
    out=args.out
    dump(out/'checks.json',reference())
    (out/'geometry').mkdir(exist_ok=True)
    write_fixture(out/'geometry'/'fixture.obj')
    write_obj(BASE,out/'geometry'/'baseline.obj')
    dump(out/'baseline.json',evaluate(BASE)[0])
    with ThreadPoolExecutor(2) as pool:
        samples=list(pool.map(lambda k:process(k,args.source,out),LABELS))
    publish(samples,out)
