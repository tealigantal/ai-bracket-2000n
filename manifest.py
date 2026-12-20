"""Portable release checksums. Ignore the working directory and machine-local files."""
import argparse
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FILE = ROOT/'SHA256SUMS'
TEXT = {'.py','.js','.cjs','.html','.md','.txt','.obj','.csv','.json','.cu','.cpp'}
INCLUDED = TEXT | {'.png','.mp4'}


def hashes():
    dirs = [ROOT/'entries',ROOT/'results',ROOT/'fracture']
    items = [p for p in ROOT.iterdir() if p.is_file() and (p.suffix in TEXT or p.name=='.gitignore')]
    for directory in dirs:
        items.extend(p for p in directory.rglob('*') if p.is_file() and p.suffix in INCLUDED)
    result = {}
    for p in items:
        key = p.relative_to(ROOT).as_posix()
        b = p.read_bytes()
        if p.suffix in TEXT or p.name=='.gitignore':
            b = b.replace(b'\r\n',b'\n')
        result[key] = sha256(b).hexdigest()
    return result


def verify(save=False):
    h = hashes()
    expected = ''.join(f'{h[k]}  {k}\n' for k in sorted(h))
    if save:
        FILE.write_text(expected,encoding='utf8',newline='\n')
    else:
        have = {path:digest for digest,path in
                (s.split('  ',1) for s in FILE.read_text(encoding='utf8').splitlines())}
        changed = [k for k in sorted(set(h)|set(have)) if h.get(k)!=have.get(k)]
        if changed:
            raise ValueError('changed or missing files: '+', '.join(changed))
    print(len(h),'files', 'indexed' if save else 'verified')


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--save',action='store_true',help='replace release checksums')
    verify(p.parse_args().save)
