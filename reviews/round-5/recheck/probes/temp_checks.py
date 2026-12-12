"""Test both temporary-path branches without writes outside the supplied workspace."""
import io
import os
import shlex
import subprocess
import tarfile
from pathlib import Path

ROOT=Path.cwd()
BASE=ROOT/'.venv/recheck'
CLONE=BASE/'scratch-checkout'
CLONE.mkdir(exist_ok=True)
archive=subprocess.run(['git','archive','fd4e3d6'],check=True,capture_output=True).stdout
with tarfile.open(fileobj=io.BytesIO(archive)) as tf:
    tf.extractall(CLONE,filter='data')
python=str(ROOT/'.venv/bin/python')
pytest=str(ROOT/'.venv/bin/pytest')
logs=[]
def run(label,args,cwd,tmp,extra=None):
    tmp.mkdir(parents=True,exist_ok=True)
    env=dict(os.environ,TMPDIR=str(tmp),MPLCONFIGDIR=str(BASE/'mpl'),PYTHONDONTWRITEBYTECODE='1')
    if extra:env.update(extra)
    p=subprocess.run(args,cwd=cwd,env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    text=f'{label}\ncwd={cwd.relative_to(ROOT)}\nTMPDIR={tmp.relative_to(ROOT)}\n$ {shlex.join(args)}\n'+p.stdout+f'exit={p.returncode}\n'
    print(text,flush=True)
    logs.append(text)
    assert p.returncode==0,text

run('original isolated reproduction',
    [pytest,'tests/test_report.py::test_a_table_that_differs_is_missing_or_is_no_longer_written_is_named',
     '--basetemp=.venv/recheck/local-temp-repro','-q'],ROOT,BASE/'tmp')
for label,tmp in [('inside scratch checkout',CLONE/'.tmp'),('outside scratch checkout',BASE/'external-tmp')]:
    # PYTHONPATH ensures harness.ROOT is the exported checkout, not the editable installation.
    extra={'PYTHONPATH':str(CLONE/'src')}
    run(label+' import root',[python,'-c','from engevals import harness; import os, tempfile; print("ROOT="+str(harness.ROOT)); print("TMPDIR="+tempfile.gettempdir()); assert harness.ROOT==__import__("pathlib").Path.cwd()'],CLONE,tmp,extra)
    run(label,[pytest,'tests/test_report.py','-q'],CLONE,tmp,extra)
(BASE/'temp-commands.txt').write_text('\n'.join(logs))
