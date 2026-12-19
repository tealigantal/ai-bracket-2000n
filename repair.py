"""Only physical interference can open a correction. Never send solver results."""
import argparse
from hashlib import sha256
import json
from design import fit,parse
from invite import BRIEF,PROVIDERS,request_one


def allowed(d):
    if not fit(d)['interference']:
        raise ValueError('装配通过，禁止返修')
    return {i for i,h in enumerate(d['heights']) if h>=68 or (i==4 and h<=16)}, d['t']>=13


def correction_prompt(d):
    indices,thickness=allowed(d)
    data=dict(material=d['material'],t=d['t'],heights=d['heights'])
    return (BRIEF+'\n原方案 '+json.dumps(data,ensure_ascii=False)+
            '\n装配干涉 '+','.join(fit(d)['interference'])+
            '\n只允许修正干涉处，其他设计参数冻结。可调高度站号（从1起）'+
            str(sorted(i+1 for i in indices))+'，厚度可调 '+str(thickness)+'。提交完整 JSON。')


def verify(name,old,record):
    indices,thickness=allowed(old)
    _,host,model=PROVIDERS[name]
    if (record.get('finish')!='stop' or record.get('endpoint')!='https://'+host+'/chat/completions'
        or record.get('requested')!=model or record.get('prompt_sha256')!=
        sha256(correction_prompt(old).encode()).hexdigest()):
        raise ValueError('无法核对装配修正来源')
    new=parse(record['content'])
    if (old['material']!=new['material'] or (not thickness and new['t']!=old['t']) or
        any(new['heights'][i]!=old['heights'][i] for i in range(5) if i not in indices)):
        raise ValueError('修改了与干涉无关的尺寸')
    return new


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--fit-only',choices=PROVIDERS,required=True)
    request_one(p.parse_args().fit_only,fit_request=True)
