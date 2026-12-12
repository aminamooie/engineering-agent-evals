import io,os,re,subprocess,tarfile,time
from pathlib import Path
root=Path.cwd();work=root/'.venv/review';export=work/'confirmation-correct';export.mkdir(exist_ok=True)
tarfile.open(fileobj=io.BytesIO(subprocess.check_output(['git','archive','ed41744']))).extractall(export,filter='data')
p=export/'src/engevals/grading.py';s=p.read_text()
needle='tools.stability_report(p["n"], p["bi"], p["dt"] * p["alpha"] / p["thickness"] ** 2, theta)'
assert s.count(needle)==1
p.write_text(s.replace(needle,re.sub(r'\bp\[','s[',needle)))
env=dict(os.environ,PYTHONPATH=str(export/'src'),TMPDIR=str(work/'tmp'),MPLCONFIGDIR=str(work/'mpl'),PYTHONDONTWRITEBYTECODE='1')
t=time.monotonic();c=subprocess.run([str(root/'.venv/bin/python'),'-m','pytest','-o','addopts=','-q'],cwd=export,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
(work/'mutant-confirmation-correct.txt').write_text(c.stdout)
print('exit',c.returncode,'seconds',round(time.monotonic()-t,1));print(c.stdout.splitlines()[-1])
for line in c.stdout.splitlines():
    if line.startswith('FAILED '): print(line)
