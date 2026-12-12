"""Independent refinement recomputation and inspection of the actual axes and plotted data."""
import importlib.util
import json
import math
import os
from pathlib import Path

import numpy as np
from engevals import numerics, series

ROOT=Path.cwd()
BASE=ROOT/'.venv/recheck'
os.environ['MPLCONFIGDIR']=str(BASE/'mpl')
def module(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    obj=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj
report=module('axes_report',ROOT/'scripts/report.py')
validate=module('axes_validate',ROOT/'scripts/validate.py')

own_space=[]
points=np.array([.1,.15,.2,.3,.5])
for theta,r,bi,pulse in [(0.5,1,0,0),(0.5,.9,.3,.03),(0,.4,0,0),(1,1,.1,0)]:
    errors=[]
    for n in [20,40,80,160]:
        curve=numerics.run(n,r/n**2,.5+1e-12,bi,pulse,theta).sample(points)
        errors.append(float(np.max(abs(curve-series.rear_face(points,bi,pulse)))))
    order=math.log2(errors[-2]/errors[-1])
    own_space.append(errors)
    print(f'grid theta={theta}, r={r}, Bi={bi}, pulse={pulse}: errors={errors}; final order={order:.8g}',flush=True)
    assert round(order,2)>=1.99 and round(order,2)<=2.01
assert np.allclose(own_space,[r[-1] for r in validate.space_study()],rtol=0,atol=1e-15)

own_time=[]
for theta,start in [(.5,True),(.5,False),(1,False)]:
    vals=[numerics.run(200,dt,.4+1e-12,.1,0,theta,start).sample(np.array([.1,.2,.3,.4])) for dt in [.01,.005,.0025,.00125]]
    differences=[float(np.max(abs(a-b))) for a,b in zip(vals,vals[1:])]
    own_time.append(differences)
    order=math.log2(differences[-2]/differences[-1])
    print(f'time theta={theta}, startup={start}: differences={differences}; final order={order:.8g}',flush=True)
assert np.allclose(own_time,[r[-1] for r in validate.time_study()],rtol=0,atol=1e-15)

from matplotlib.figure import Figure
save=Figure.savefig
captures={}
def intercept(fig,path,*args,**kwargs):
    path=Path(path)
    if path.name in ['uncertainty.png','convergence.png']:
        captures[path.name]=fig
        print(path.name,'axes:',[(a.get_xscale(),a.get_yscale()) for a in fig.axes],flush=True)
        if path.name=='uncertainty.png':
            print('uncertainty titles:',[a.get_title() for a in fig.axes],flush=True)
            plotted=np.concatenate([c.get_offsets()[:,0] for c in fig.axes[1].collections])
            independent=[]
            cases={c['id']:c for c in json.loads((ROOT/'cases/flash-v1/cases.json').read_text())}
            for p in (ROOT/'runs/main').glob('*/*.jsonl'):
                records=[json.loads(t) for t in p.read_text().splitlines()]
                c=cases[records[0]['header']['instance']]
                a=next(r['args'] for r in reversed(records[1:]) if r['tool']=='report')
                o=c['oracle']
                factor=(a['thickness_m']/o['thickness_m'])**2 if c['record']['thickness'] is None else 1
                independent.append((a['alpha_m2_s']-o['intervals'][a['model']][0]*factor)/a['alpha_std_m2_s'])
            assert len(plotted)==160 and np.allclose(sorted(plotted),sorted(independent),atol=1e-12,rtol=0)
            print('Figure 3: all 160 right-panel coordinates equal independent graded ratios',flush=True)
        else:
            assert all(a.get_xscale()==a.get_yscale()=='log' for a in fig.axes)
            assert np.allclose([l.get_ydata() for l in fig.axes[0].lines[:4]],own_space,rtol=0,atol=1e-15)
            assert np.allclose([l.get_ydata() for l in fig.axes[1].lines[:3]],own_time,rtol=0,atol=1e-15)
            print('Figure 21: both panels log/log; all seven plotted series independently verified',flush=True)
    return save(fig,path,*args,**kwargs)
Figure.savefig=intercept
out=BASE/'own-figures'
out.mkdir(exist_ok=True)
report.fig_uncertainty(out/'uncertainty.png')
import matplotlib.pyplot as plt
plt.rcdefaults()
validate.plots(out)
for fresh,kept in [(out/'uncertainty.png',ROOT/'report/figures/uncertainty.png'),(out/'convergence.png',ROOT/'validation/convergence.png')]:
    print(str(kept.relative_to(ROOT)), 'byte-identical redraw:',fresh.read_bytes()==kept.read_bytes(),flush=True)
