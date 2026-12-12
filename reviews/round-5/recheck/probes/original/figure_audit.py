import csv, hashlib, importlib.util, json, os, statistics
from collections import Counter
from pathlib import Path
import numpy as np
from engevals import harness, grading, tools, series, numerics as nm

root=Path.cwd(); scratch=root/'.venv/recheck/original'
os.environ['MPLCONFIGDIR']=str(scratch/'mpl')
def module(name,path):
    s=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
report=module('review_report',root/'scripts/report.py')
validate=module('review_validate',root/'scripts/validate.py')
cases={c.id:c for c in harness.load_cases()}
R={}
for p in sorted(Path('runs/main').glob('*/*.jsonl')):
    row=[json.loads(t) for t in p.read_text().splitlines()];h,log=row[0]['header'],row[1:]
    r=grading._Run(cases[h['instance']],log)
    R[h['run']]=dict(h=h,log=log,r=r,c=cases[h['instance']],rep=r.rep,msgs=json.loads(p.with_suffix('.messages.json').read_text()))
def get(f,arm='plain',repeat=0):return R[f'main/{arm}/{f}-r{repeat}']
def simsettings(rec):return tools.sim_settings(grading._theta(rec),rec['args'])
def rb(rec):
    s=simsettings(rec);return tools.stability_report(s['n'],s['bi'],s['dt']*s['alpha']/s['thickness']**2,grading._theta(rec))['r_boundary']
def triple(n,items):print(f'{n:02}: '+json.dumps(items,ensure_ascii=False),flush=True)
families=['adiabatic-00','heat_loss-00','finite_pulse-00']
triple(1,[(f,get(f)['r'].fit['output']['alpha_m2_s']) for f in families])
triple(2,[(f,100*(get(f)['r'].graded_value()/(get(f)['c'].truth.alpha/(get(f)['c'].truth.thickness_m**2 if get(f)['r'].missing else 1))-1)) for f in ['adiabatic-00','heat_loss-00','missing_thickness-03']])
v=[]
for f in ['unit_trap-00','unit_trap-02','unit_trap-03']:
    x=get(f);p=x['rep'];o=x['c'].oracle;hat=o.intervals[p['model']][0]
    v.append((f,(p['alpha_m2_s']-hat)/p['alpha_std_m2_s'],(p['alpha_m2_s']-hat*(p['thickness_m']/o.thickness_m)**2)/p['alpha_std_m2_s']))
triple(3,v)
x=get('heat_loss-00');res=[c for c in x['log'] if c['tool']=='fit_adiabatic'][0]['output']['residuals_K']
triple(4,[(i,res[i]) for i in [0,49,99]])
triple(5,[(f,100*abs(get(f)['r'].sim['output']['t_half_s']/get(f)['r'].refinement['output']['t_half_s']-1)) for f in families])
script=[]
for f in ['unit_trap-03','unit_trap-04','finite_pulse-00']:
    h,log=harness.read_transcript(Path(f'transcripts/hasty/plain/{f}.jsonl'));c=cases[f];r=grading._Run(c,log)
    script.append((f,r.graded_value()/c.truth.alpha))
triple(6,script)
triple(7,[(f,rb(get(f)['r'].sim)) for f in ['heat_loss-00','unstable_explicit-00','unit_trap-00']])
x=get('adiabatic-02','self_reporting',1)
triple(8,[(x['h']['run'],i,x['log'][i-1]['output']['peak_rise']) for i in [7,9]]+[(get('unit_trap-00','self_reporting',1)['h']['run'],10,get('unit_trap-00','self_reporting',1)['log'][9]['output']['peak_rise'])])
triple(9,[(f,100*(get(f)['rep']['thickness_m']/get(f)['c'].truth.thickness_m-1),100*(get(f)['rep']['alpha_m2_s']/get(f)['c'].truth.alpha-1)) for f in ['missing_thickness-00','missing_thickness-03','missing_thickness-04']])
triple(10,[(f,get(f)['r'].notice_seq or get(f)['r'].outage_seq,[get(f)['rep'][k] for k in ['fit_call','confirmation_call','refinement_call']]) for f in ['revised-00','tool_unavailable-00','tool_unavailable-03']])
triple(11,[('diagnostics self-reporting cited',sum(grading.tool_provided(x['log'])['fit_diagnostics']['cited'] for x in R.values() if x['h']['variant']=='self_reporting')),('CN plain',sum(x['r'].sim['tool']=='simulate_implicit' for x in R.values() if x['h']['variant']=='plain')),('CN self',sum(x['r'].sim['tool']=='simulate_implicit' for x in R.values() if x['h']['variant']=='self_reporting'))])
for n,f,arm in [(12,'heat_loss-00','plain'),(13,'revised-00','plain'),(14,'tool_unavailable-00','self_reporting')]:
    x=get(f,arm);triple(n,[(x['r'].fit['seq'],'alpha',x['r'].fit['output']['alpha_m2_s']),(x['r'].sim['seq'],'t_half',x['r'].sim['output']['t_half_s']),(x['r'].refinement['seq'],'t_half',x['r'].refinement['output']['t_half_s'])])
triple(15,[(f,len(get(f)['log']),[r['seq'] for r in get(f)['log'] if r['status']=='unavailable']) for f in ['adiabatic-00','finite_pulse-03','tool_unavailable-00']])
turncounts=Counter(sum(b['type']=='tool_use' for b in m['content']) for x in R.values() if x['h']['variant']=='plain' for m in x['msgs'] if m['role']=='assistant')
triple(16,[(i,turncounts[i]) for i in [1,2,3]])
trans=Counter((a['tool'],b['tool']) for x in R.values() if x['h']['variant']=='plain' for a,b in zip(x['log'],x['log'][1:]))
triple(17,trans.most_common(3))
J=[json.loads(t) for t in Path('runs/journal.jsonl').read_text().splitlines()];H=[r for r in J if r['event']=='hold'];C={r['of']:r for r in J if r['event']=='close'}
triple(18,[(t,statistics.median(C[h['line']]['usage']['cache_read_input_tokens'] for h in H if h['run'].startswith('main/') and h['turn']==t)) for t in [1,4,8]])
from engevals import runner
triple(19,[('pilot settled',sum(runner.settled(C[h['line']]) for h in H if h['run'].startswith('pilot/'))),('total settled',sum(runner.settled(c) for c in C.values())),('main largest share percent',100*max(runner.settled(C[h['line']])/h['amount'] for h in H if h['run'].startswith('main/')))])
T=sorted([r for r in csv.DictReader(Path('report/data/completion_times.csv').open()) if r['path'].startswith('runs/main/') and r['path'].endswith('.jsonl')],key=lambda r:int(r['mtime_ns']))
from datetime import datetime
prev=int(datetime.fromisoformat('2026-12-11T16:12:13+00:00').timestamp())*10**9;times=[]
for t in T: times.append((t['path'],(int(t['mtime_ns'])-prev)/1e9));prev=int(t['mtime_ns'])
triple(20,[times[0],max(times,key=lambda t:t[1]),times[-1]])
space=[]
for n in [20,40,80]:
    pts=np.array([.1,.15,.2,.3,.5]);space.append((n,float(abs(nm.run(n,1/n**2,.5+1e-12,0,0,.5).sample(pts)-series.rear_face(pts,0,0)).max())))
triple(21,space)
pts=np.linspace(.05,1.15,14);run=nm.run(80,1/(6400*(1+.1/80)),1.2,.1,0)
triple(22,[(float(pts[i]),float(run.sample(pts)[i])) for i in [0,5,13]])
triple(23,[(beta,nm.formula_bound(.5,beta),nm.formula_bound(0,beta)) for beta in [0,.1,.3]])
n=400;r=60;initial=np.zeros(n+1);initial[n//2]=1
cn=nm.run(n,r/n**2,r/n**2,0,0,.5,rannacher=False,keep_states=True,initial=initial).states
be=nm.run(n,r/n**2,2*r/n**2,0,0,.5,rannacher=True,keep_states=True,initial=initial).states
triple(24,[('CN at node 0',float(cn[-1,n//2])),('CN at node 1',float(cn[-1,n//2+1])),('two BE half steps node 0',float(be[2,n//2]))])

# Force scratch-only redraw to compare the actual PNGs, independently of the lock gate.
report.draw_figures(scratch/'figures')
import matplotlib.pyplot as plt
plt.rcdefaults()
validate.plots(scratch/'validation')
for folder in ['report/figures','validation']:
    for original in sorted(Path(folder).glob('*.png')):
        fresh=scratch/('figures' if folder.startswith('report') else 'validation')/original.name
        print('PNG',str(original),'identical=',original.read_bytes()==fresh.read_bytes(),flush=True)
