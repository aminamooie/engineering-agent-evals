import subprocess,re,json
from pathlib import Path
hist=Path('/tmp/engineering-evals-history.patch').read_text()
files=subprocess.check_output(['git','ls-files','-z']).split(b'\0')
patterns={
'personal_path':r'(?i)(?:/Users/|/home/|[A-Z]:\\Users\\|/private/var/)',
'off_scope':r'(?i)\b(?:porous[ -]media|groundwater|petroleum|geothermal|aquifer|Darcy|permeability|reservoir)\b',
'likely_secret':r'(?:sk-ant-[A-Za-z0-9_-]{10,}|AKIA[A-Z0-9]{16}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|gh[pousr]_[A-Za-z0-9]{20,})',
'email':r'[A-Za-z0-9][A-Za-z0-9._%+-]*@[A-Za-z0-9.-]+\.[A-Za-z]{2,}'
}
for kind,pat in patterns.items():
    hits=[]
    for n,line in enumerate(hist.splitlines(),1):
        for match in re.finditer(pat,line):
            s=match.group()
            if kind=='email' and (s.endswith('@users.noreply.github.com') or re.search(r'Co-Authored-By: Claude Opus 5\.5 <noreply@anthropic\.com>',line)):continue
            hits.append((n,s))
    print('history',kind,'hits',hits)
for kind,pat in patterns.items():
    hits=[]
    for f in files:
        if not f:continue
        p=Path(f.decode());raw=p.read_bytes()
        if b'\x00' in raw:continue
        for n,line in enumerate(raw.decode().splitlines(),1):
            for match in re.finditer(pat,line):
                s=match.group()
                if kind=='email' and s.endswith('@users.noreply.github.com'):continue
                hits.append((str(p),n,s))
    print('working_tree',kind,'hits',hits)
print('commits_scanned=',subprocess.check_output(['git','rev-list','--all','--count'],text=True).strip(),'history_lines=',len(hist.splitlines()),'tracked_files=',len([x for x in files if x]))
# Inspect metadata in the only tracked binary artifacts.
for f in files:
    if f.endswith(b'.png'):
        raw=Path(f.decode()).read_bytes();pos=8;meta=[]
        while pos<len(raw):
            n=int.from_bytes(raw[pos:pos+4],'big');typ=raw[pos+4:pos+8];data=raw[pos+8:pos+8+n]
            if typ in [b'tEXt',b'iTXt',b'zTXt',b'eXIf']:meta.append((typ.decode(),data.decode(errors='replace')))
            pos+=12+n
        print('png_metadata',f.decode(),meta)
