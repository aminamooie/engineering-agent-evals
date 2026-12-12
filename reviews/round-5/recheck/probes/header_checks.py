"""Verify checkable redaction counts and links, preserving limits when originals are unavailable."""
import json
import re
import subprocess
from collections import Counter
from pathlib import Path

ROOT=Path.cwd()
review=ROOT/'reviews/round-5/review.md'
header,body=review.read_text().split('\n---\n',1)
base=review.parent/'probes'
files=sorted(base.glob('*'))
print('probe files:',len(files),'Python:',sum(p.suffix=='.py' for p in files),'text:',sum(p.suffix=='.txt' for p in files))
counts={p.name:p.read_text().count('pytest-of-<user>') for p in files if p.suffix=='.txt' and 'pytest-of-<user>' in p.read_text()}
assert sum(counts.values())==33 and len(counts)==8
print('pytest-of-<user>:',sum(counts.values()),'occurrences in',len(counts),'outputs:',json.dumps(counts,sort_keys=True))
trailing=[(p.name,i) for p in files if p.suffix=='.txt' for i,l in enumerate(p.read_text().splitlines(),1) if re.search(r'[ \t]+$',l)]
print('remaining trailing whitespace:',len(trailing))
assert not trailing
old=(base/'old-tests-output.txt').read_text().splitlines()
truncated=[i for i,l in enumerate(old,1) if '....venv/review/' in l]
print('old-tests-output.txt truncated-prefix candidate lines:',truncated)
assert len(truncated)==5
private=[(p.name,i,l.strip()) for p in files if p.suffix=='.txt' for i,l in enumerate(p.read_text().splitlines(),1) if '/private' in l]
print('retained private path truncations:',private)
assert len(private)==2 and {n for n,_,_ in private}=={'check-10.txt','local-temp-test.txt'}
assert '/.../clone/.venv/review/local-temp-repro/' in body
assert '/private/tmp' not in body and '/Users/' not in body
print('finding 3 absolute /.../clone/ retained; no full reviewed-checkout prefix in review body')
targets=re.findall(r'\]\(([^)]+)\)',body)
valid=[]
for t in targets:
    if '://' in t:continue
    path,line=t.rsplit(':',1)
    # User and header explicitly say root-relative and at df7944c.
    text=subprocess.run(['git','show',f'df7944c:{path}'],capture_output=True,text=True,check=True).stdout
    assert 0<int(line)<=len(text.splitlines()),t
    valid.append(t)
print('root-relative review file:line targets valid at df7944c:',len(valid))
script_paths=[]
for p in files:
    if p.suffix!='.py':continue
    for name in re.findall(r"\.venv/review/[a-z_-]+\.(?:py|txt)",p.read_text()):
        script_paths.append(name)
        assert (base/Path(name).name).is_file(),name
print('explicit .venv/review script dependencies committed:',len(set(script_paths)))
print('redaction history untestable without originals: exact removed checkout prefix, 300 trailing-space lines in 12 files, reviewer timing/model/effort/CLI, and omitted scratch contents')
freeze=json.loads((ROOT/'prereg/FREEZE.json').read_text())['sha256']
print('freeze files:',len(freeze))
assert len(freeze)==202
changed=[]
before=json.loads(subprocess.run(['git','show','ed41744:prereg/FREEZE.json'],check=True,text=True,capture_output=True).stdout)['sha256']
changed=[k for k,v in freeze.items() if k in before and before[k]!=v]
added=sorted(set(freeze)-set(before))
print('frozen digest changes since ed41744:',changed)
print('frozen additions:',added)
assert added==['scripts/report.py','tests/test_report.py']
same=['runs','cases','transcripts','validation','FINDINGS.md','prereg/criteria.json','prereg/DRYRUN.md','src/engevals/arms.py','src/engevals/fitting.py','src/engevals/grading.py','src/engevals/instances.py','src/engevals/numerics.py','src/engevals/runner.py','src/engevals/tools.py','src/engevals/series.py']
p=subprocess.run(['git','diff','--exit-code','df7944c','fd4e3d6','--',*same],capture_output=True,text=True)
assert p.returncode==0,p.stdout
print('rules, cases, runs, grades, findings and validation unchanged: git diff exit=0, no output')
