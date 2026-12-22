"""Optional explicit recovery of a provider-truncated, empty response only."""
import argparse
import json
from hashlib import sha256
from invite import BRIEF,PROVIDERS,request_one

MAXIMUM={'deepseek':{'max_tokens':393216},'qwen':{'max_completion_tokens':262144},
         'doubao':{'max_completion_tokens':262144},'kimi':{'max_completion_tokens':1048576}}


def allowance(name,folder):
    doc=json.loads((folder/f'{name}.json').read_text(encoding='utf8'))
    _,host,model=PROVIDERS[name]
    if (doc.get('finish')!='length' or doc.get('content')!='' or not doc.get('end')
        or doc.get('requested')!=model or doc.get('endpoint')!='https://'+host+'/chat/completions'
        or doc.get('prompt_sha256')!=sha256(BRIEF.encode()).hexdigest()):
        raise ValueError('requires a verified empty length stop')
    return MAXIMUM[name]


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('provider',choices=MAXIMUM)
    request_one(p.parse_args().provider,empty_retry=True)
