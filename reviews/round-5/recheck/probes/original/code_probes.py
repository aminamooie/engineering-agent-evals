import contextlib, importlib.util, io, json, shutil, subprocess
from pathlib import Path
from engevals import harness

root=Path.cwd();out=root/'.venv/recheck/original/probes';out.mkdir(exist_ok=True)
good=out/'good.jsonl';bad=out/'bad.jsonl'
shutil.copyfile(root/'runs/main/plain/unstable_explicit-00-r1.jsonl',good)
bad.write_text('a corrupted explicitly selected transcript\n')
for paths in [[bad],[good,bad]]:
    p=subprocess.run([str(root/'.venv/bin/python'),'-m','engevals.harness','replay',*[str(p) for p in paths]],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    print('explicit paths:',[p.name for p in paths],'exit:',p.returncode,'output:',p.stdout.strip(),flush=True)
rel=good.relative_to(root)
found=harness.transcripts_under([rel,good])
print('same file relative and absolute: selected',len(found),'unique resolved',len({p.resolve() for p in found}),flush=True)

s=importlib.util.spec_from_file_location('report_probe',root/'scripts/report.py');r=importlib.util.module_from_spec(s);s.loader.exec_module(r)
base=out/'data';shutil.copytree(root/'report/data',base,dirs_exist_ok=True)
for name in ['runs.csv','calls.csv','turns.csv','scripted.csv','SOURCES.md']:
    file=base/name;original=file.read_bytes();file.write_bytes(original+b'corrupt\n')
    problems=r.check(data=base)
    print('changed',name,'detected:',any(name in p for p in problems),flush=True)
    file.write_bytes(original)
# This is deliberately a given source input, not one of the generated outputs.
file=base/'completion_times.csv';file.write_bytes(file.read_bytes()+b'corrupt\n')
print('changed completion_times.csv at comparison destination detected:',bool(r.check(data=base)),flush=True)
print('GIVEN inputs explicitly excluded:',r.GIVEN,flush=True)
