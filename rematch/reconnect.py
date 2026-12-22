"""One connection recovery, same DashScope HTTPS hostname, payload and model.
Only a failed URL connection with no returned model, content or usage is eligible.
No extra request is made once a connection accepts the original POST.
"""
import http.client
import json
import socket
import urllib.request as u
import invite
from submissions import verify_protocol,verify_source,BRIEF,SOURCE

def recover():
    verify_protocol()
    name='qwen'
    host='dashscope.aliyuncs.com'
    f=SOURCE/'qwen.json'
    rec=verify_source(f,name,BRIEF)
    assert rec['finish']=='URLError' and rec['content']=='' and not rec.get('returned') and not rec.get('tokens')
    assert not (SOURCE/'qwen.retry.json').exists()
    dns='https://dns.alidns.com/resolve?name='+host+'&type=A'
    addresses=[x['data'] for x in json.load(u.urlopen(dns,timeout=15))['Answer'] if x['type']==1]
    link=None
    for addr in sorted(addresses,key=lambda a:not a.startswith('39.')):
        conn=http.client.HTTPSConnection(host,timeout=12)
        conn._create_connection=lambda endpoint,*a,**kw:socket.create_connection((addr,443),*a,**kw)
        try:
            conn.connect()   # Certificate chain, SNI and original hostname verified by HTTPSConnection.
            conn.sock.settimeout(None)
            link=conn
            break
        except OSError:
            conn.close()
    if link is None:
        raise RuntimeError('No verified connection; no submission')
    class Connected(u.HTTPSHandler):
        def https_open(self,req):
            assert req.full_url==rec['endpoint'] and req.host==host and req.get_method()=='POST'
            return self.do_open(lambda *args,**kwargs:link,req)
    u.install_opener(u.build_opener(u.ProxyHandler({}),Connected()))
    log=SOURCE/'transport'
    log.mkdir(exist_ok=True)
    with (log/f.name).open('xb') as out:out.write(f.read_bytes())
    invite.SOURCE=SOURCE/'restored'
    invite.request_one(name)
    (invite.SOURCE/f.name).replace(f)
if __name__=='__main__':
    recover()
