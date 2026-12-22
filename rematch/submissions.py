"""Read visible answers only. Every design and permitted correction is auditable."""
from hashlib import sha256
import json
from design import parse
from design import OPTIONS, validate
from mechanism import fit
from invite import BRIEF, SOURCE, PROVIDERS, ROOT


def digest(text):
    return sha256(text.encode('utf8')).hexdigest()


def verify_protocol():
    freeze = json.loads((ROOT/'protocol.json').read_text(encoding='utf8'))
    for path,expected in freeze['files'].items():
        data = (ROOT/path).read_text(encoding='utf8')
        if digest(data)!=expected:
            raise ValueError('protocol changed '+path)
    if freeze['brief_sha256']!=digest(BRIEF):
        raise ValueError('changed brief')


def verify_source(path,name,prompt):
    doc = json.loads(path.read_text(encoding='utf8'))
    _,host,model = PROVIDERS[name]
    if (doc['requested']!=model or doc['endpoint']!='https://'+host+'/chat/completions'
        or doc['prompt_sha256']!=digest(prompt) or not doc.get('end')):
        raise ValueError('unexpected source')
    return doc


def original_design(name,folder=SOURCE):
    rec = verify_source(folder/f'{name}.json',name,BRIEF)
    retry = folder/f'{name}.retry.json'
    if retry.exists():
        from retry_empty import allowance
        params = allowance(name,folder)
        rec = verify_source(retry,name,BRIEF)
        if rec.get('retry_parameters')!=params:
            raise ValueError('unverified empty retry')
    if rec.get('finish')!='stop':
        raise ValueError('incomplete: '+str(rec.get('finish')))
    return parse(rec['content'])


def editable(d):
    # The catalogue is safe by construction. Only a physical clash, including
    # an out-of-envelope dimension, can ever lead to this exception.
    gaps = fit(d)['interference']
    if not gaps:
        raise ValueError('no interference, no resubmission')
    affected = {'shoe_overlap':[('arm',5),('pad',1)],'arm_side':[('arm',1)],'fork_side':[('arm',1)],
                'shaft_retainer':[('cheeks',1)],'arm_pivot':[('arm',2),('pivot',1)],
                'arm_output':[('arm',3),('output',1)],'cheek_eye':[('cheeks',4),('pivot',1)],
                'output_eye':[('output',1)],'roof_socket':[('cheeks',k) for k in (2,3,4)],
                'crossmember':[('arm',2)],'floor':[('pad',1)],
                'face':[('pad',1),('arm',4),('arm',5)],
                'firewall':[('arm',4),('arm',5)]}
    keys = {(k,i) for gap in gaps for k,i in affected.get(gap,[])
            if gap=="shoe_overlap" or d[k][i] not in OPTIONS[k][i]}
    if not keys:
        raise ValueError('no correctable clash')
    return sorted(keys)


def correction_prompt(d):
    fields = editable(d)
    return (BRIEF+'\n原稿 '+json.dumps(d,ensure_ascii=False)+'\n实际装配干涉 '+
            ','.join(fit(d)['interference'])+'。只可修正以下数组元素，下标从零起算 '+
            str(fields)+'。其他尺寸和所有材料冻结。提交完整 JSON。')


def locked(name,folder=SOURCE):
    d = original_design(name,folder)
    change = folder/f'{name}.fit.json'
    if change.exists():
        rec = verify_source(change,name,correction_prompt(d))
        if rec.get('finish')!='stop':
            raise ValueError('incomplete fit correction')
        new = parse(rec['content'])
        allowed = editable(d)
        for key in OPTIONS:
            for i,item in enumerate(d[key]):
                if item!=new[key][i] and (key,i) not in allowed:
                    raise ValueError('changed unrelated field')
        d = new
    validate(d)
    if fit(d)['interference']:
        raise ValueError('interference')
    return d


if __name__=='__main__':
    from design import quote
    verify_protocol()
    for name in PROVIDERS:
        try:
            d = locked(name)
            print(name,d,quote(d)['points'])
        except (OSError,ValueError,KeyError) as e:
            print(name,type(e).__name__,e)
