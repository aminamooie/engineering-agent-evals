import io, os, re, subprocess, tarfile, time
from pathlib import Path

root=Path.cwd();work=root/'.venv/review';export=work/'ed41744'
export.mkdir(exist_ok=True)
archive=subprocess.check_output(['git','archive','ed41744'])
tarfile.open(fileobj=io.BytesIO(archive)).extractall(export,filter='data')
gr=export/'src/engevals/grading.py';ru=export/'src/engevals/runner.py'
G=gr.read_text();U=ru.read_text()
block='''    rep = tools.stability_report(p["n"], p["bi"], p["dt"] * p["alpha"] / p["thickness"] ** 2, theta)  # as _stability's
    if not rep["meets_criterion"]:
        why = f"r = {rep['r']:.3g}, r(1+Bi/N) = {rep['r_boundary']:.6g}"
        return FAIL, f"the cited refinement at seq {partner['seq']} fails its scheme's stability criterion: {why}"
'''
assert G.count(block)==1
geo='geo = 1.0 if u.get("inference_geo") == "global" else GEO_FACTOR'
settled='return cost(close["usage"]) if close.get("reason") == "usage" and "usage" in close else close["charged"]'
assert U.count(geo)==1 and U.count(settled)==1
mutants=[
 ('baseline',G,U),
 ('39-remove',G.replace(block,''),U),
 ('39-monotone',G.replace(block,block.replace('rep["meets_criterion"]','rep["monotone"]')),U),
 ('39-confirmation',G.replace(block,re.sub(r'\bp\[','s[',block)),U),
 ('40-list',G,U.replace(geo,'geo = 1.0')),
 ('40-surcharge',G,U.replace(geo,'geo = GEO_FACTOR')),
 ('40-us-list',G,U.replace(geo,'geo = 1.0 if u.get("inference_geo") in ("global", "us") else GEO_FACTOR')),
 ('40-journal',G,U.replace(settled,'return close["charged"]')),
]
env=dict(os.environ,PYTHONPATH=str(export/'src'),TMPDIR=str(work/'tmp'),MPLCONFIGDIR=str(work/'mpl'),PYTHONDONTWRITEBYTECODE='1')
for name,g,u in mutants:
    gr.write_text(g);ru.write_text(u)
    t=time.monotonic();p=subprocess.run([str(root/'.venv/bin/python'),'-m','pytest','-q'],cwd=export,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    (work/f'mutant-{name}.txt').write_text(p.stdout)
    failures=[s for s in p.stdout.splitlines() if s.startswith('FAILED ')]
    summary=p.stdout.splitlines()[-1]
    print(name,'exit',p.returncode,'seconds',round(time.monotonic()-t,1),summary,flush=True)
    for s in failures: print(' ',s,flush=True)
gr.write_text(G);ru.write_text(U)
