"""A transport restart is restricted to a closed, empty, unterminated stream.

Never resume a live stream, a provider length stop, a refusal or visible output.
The frozen invite.request_one builds and sends the original default request.
"""
import argparse
from submissions import verify_source, verify_protocol, SOURCE, BRIEF, PROVIDERS
import invite


def eligible(name,folder=SOURCE):
    path = folder/f'{name}.json'
    r = verify_source(path,name,BRIEF)
    if (r.get('content')!='' or r.get('finish') not in
            ('interrupted','IncompleteRead','ConnectionResetError','RemoteDisconnected')
        or not r.get('end') or r.get('retry_parameters')
        or (folder/f'{name}.fit.json').exists() or (folder/f'{name}.retry.json').exists()):
        raise ValueError('not an interrupted empty stream')
    return path


def reconnect(name):
    verify_protocol()
    original = eligible(name)
    archive = SOURCE/'transport'
    archive.mkdir(exist_ok=True)
    # Exclusive creation also prevents concurrent or duplicate restart attempts.
    before = original.read_bytes()
    with (archive/original.name).open('xb') as out:
        out.write(before)
    invite.SOURCE = SOURCE/'reconnected'
    invite.request_one(name)
    if original.read_bytes()!=before:
        raise ValueError('entry changed while handling transport incident')
    (invite.SOURCE/original.name).replace(original)


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('provider',choices=PROVIDERS)
    reconnect(p.parse_args().provider)
