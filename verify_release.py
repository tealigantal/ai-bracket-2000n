"""Check the published evidence offline. Does not invoke a model, browser or CCX."""
import csv
import re
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from audit import audit, require
from bench import ROOT, OFFICIAL, read
from budget import census
from history import export
from manifest import verify
from peak_contact import batch, NAMES
from premium_contact import study
from report import report
from scoring import proof_of_concept


def check_links():
    for doc in ROOT.glob('*.md'):
        for href in re.findall(r'\]\(([^)]+)\)',doc.read_text(encoding='utf8')):
            if href.startswith(('https://','http://','#')):
                continue
            target = (ROOT/href.split('#')[0]).resolve()
            require(ROOT in target.parents and target.exists(),f'broken link in {doc.name}: {href}')


def check():
    if not __debug__:
        raise RuntimeError('Do not use python -O for evidence checks')
    verify()
    check_links()
    from inventory import build as check_inventory
    check_inventory()
    from fracture.verify import audit as fracture_audit
    fracture_audit()
    tests = unittest.defaultTestLoader.discover(str(ROOT),'test_*.py')
    if not unittest.TextTestRunner().run(tests).wasSuccessful():
        raise ValueError('unit tests')
    data = ROOT/'results'
    require(census()==read(data/'budget.json'),'catalogue totals')
    require(proof_of_concept(data/'checks')==read(data/'checks/verified.json'),'reference tests')
    measured = audit(data)
    require(measured==read(data/'audit.json'),'audit summary')
    for name,detail in measured['checks'].items():
        require((detail['records'],detail['steps'],detail['frames'])==(20,170,27),name+' records')
        require(not detail['main_review'] and not detail['supplement_review'],name+' review')
    batch(data,NAMES,[1,2,3],True)
    study(data,check=True)
    with tempfile.TemporaryDirectory(prefix='pedal-review-') as folder:
        folder = Path(folder)
        history = folder/'history.csv'
        html = folder/'report.html'
        export(data,history)
        with history.open(encoding='utf8',newline='') as f:
            rows = list(csv.DictReader(f))
        require(Counter(r['design'] for r in rows)=={name:230 for name in OFFICIAL},'history counts')
        require(len({r['source'] for r in rows})==96,'history sources')
        report(data,OFFICIAL,html)
        for output in (history,html):
            require(output.read_text(encoding='utf8')==(data/output.name).read_text(encoding='utf8'),
                    output.name+' differs from the regenerated file')
    print('Offline checks passed. This verifies records, not vehicle safety.')


if __name__=='__main__':
    check()
