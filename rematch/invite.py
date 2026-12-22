"""Paid collection only. No automatic retries. One immutable record per provider."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
import argparse
import json
import os
from pathlib import Path
import urllib.request
import urllib.error

PROVIDERS = {
    'doubao': ('ARK_API_KEY', 'ark.cn-beijing.volces.com/api/v3', 'doubao-seed-2-1-pro-260915'),
    'qwen': ('DASHSCOPE_API_KEY', 'dashscope.aliyuncs.com/compatible-mode/v1', 'qwen4-max'),
    'deepseek': ('DEEPSEEK_API_KEY', 'api.deepseek.com', 'deepseek-v4-pro'),
    'kimi': ('MOONSHOT_API_KEY', 'api.moonshot.cn/v1', 'kimi-k3.1-pro'),
}
ROOT = Path(__file__).resolve().parent
SOURCE = ROOT/'entries'
BRIEF = (ROOT/'brief.txt').read_text(encoding='utf-8')


def now():
    return datetime.now(timezone.utc).isoformat()


def payload(model,prompt):
    return {'model':model, 'messages':[{'role':'user','content':prompt}], 'stream':True}


def request_one(name, *, fit_request=False, empty_retry=False):
    key,host,model = PROVIDERS[name]
    url = f'https://{host}/chat/completions'
    prompt=BRIEF
    if name=='deepseek' and os.name=='nt':
        # An existing terminal can predate a key rotation in the user profile.
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,'Environment') as env:
                value = winreg.QueryValueEx(env,key)[0]
                if value:
                    os.environ[key] = value
        except FileNotFoundError:
            pass
    if fit_request:
        from submissions import correction_prompt,original_design
        original=original_design(name,SOURCE)
        prompt=correction_prompt(original)
    body=payload(model,prompt)
    if empty_retry:
        if fit_request:
            raise ValueError('conflicting routes')
        from retry_empty import allowance
        body.update(allowance(name,SOURCE))
    req = urllib.request.Request(url,data=json.dumps(body,ensure_ascii=False).encode(),
        headers={'Authorization':'Bearer '+os.environ[key],'Content-Type':'application/json'})
    if fit_request or empty_retry:
        if not SOURCE.is_dir():
            raise ValueError('Missing originals')
    else:
        SOURCE.mkdir(exist_ok=True)
    suffix='.fit' if fit_request else '.retry' if empty_retry else ''
    file = SOURCE/(name+suffix+'.json')
    record = dict(requested=model,endpoint=url,start=now(),prompt_sha256=sha256(prompt.encode()).hexdigest(),
                  finish='interrupted')
    if empty_retry:
        record['retry_parameters']={k:v for k,v in body.items() if k not in ('model','messages','stream')}
    with file.open('x',encoding='utf-8') as f:
        json.dump(record,f)
    parts = []
    try:
        with urllib.request.urlopen(req) as stream:
            for line in stream:
                if not line.startswith(b'data:'):
                    continue
                data=line[5:].strip()
                if data==b'[DONE]':
                    break
                if not data:
                    continue
                msg=json.loads(data)
                if msg.get('error'):
                    record['finish']='provider_error'
                    break
                if msg.get('model'):
                    record['returned']=msg['model']
                if msg.get('usage'):
                    record['tokens']={k:v for k,v in msg['usage'].items()
                                      if k in ('total_tokens','prompt_tokens','completion_tokens')}
                for choice in msg.get('choices') or []:
                    content=choice.get('delta',{}).get('content')
                    if isinstance(content,str):
                        parts.append(content)
                    if choice.get('finish_reason'):
                        record['finish']=choice['finish_reason']
    except urllib.error.HTTPError as e:
        record['finish']=f'http_{e.code}'
    except Exception as e:
        record['finish']=type(e).__name__
    record.update(end=now(),content=''.join(parts))
    tmp=file.with_suffix('.pending')
    tmp.write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
    tmp.replace(file)
    print(name,record['finish'],len(record['content']),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--collect',action='store_true')
    mode.add_argument('--fit-only',choices=PROVIDERS)
    args=parser.parse_args()
    if args.fit_only:
        request_one(args.fit_only,fit_request=True)
        raise SystemExit(0)
    if any(not os.environ.get(k) for k,_,_ in PROVIDERS.values()):
        raise SystemExit('Missing provider credentials')
    if SOURCE.exists():
        raise SystemExit('Existing collection, refusing to resubmit')
    from submissions import verify_protocol
    verify_protocol()
    SOURCE.mkdir()
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(request_one,PROVIDERS))
