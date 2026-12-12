"""Recompute diagnostics directly from JSON transcripts and the frozen oracle, then check generated data."""
import csv
import importlib.util
import json
import math
from pathlib import Path

ROOT = Path.cwd()
cases = {c['id']:c for c in json.loads((ROOT/'cases/flash-v1/cases.json').read_text())}
rows = []
for p in sorted((ROOT/'runs/main').glob('*/*.jsonl')):
    log = [json.loads(t) for t in p.read_text().splitlines()]
    h = log[0]['header']
    a = next(r['args'] for r in reversed(log[1:]) if r['tool']=='report')
    c = cases[h['instance']]
    o = c['oracle']
    missing = c['record']['thickness'] is None
    L, L0 = a['thickness_m'], o['thickness_m']
    hat, u, alpha = o['intervals'][a['model']][0], a['alpha_std_m2_s'], a['alpha_m2_s']
    at_L = (L/L0)**2
    metric = (alpha - hat*(at_L if missing else 1))/u
    agent = (alpha - hat*at_L)/u
    # A separate expression in alpha/L^2 and u/L^2 tests missing thickness.
    graded = ((alpha/L**2 - hat/L0**2)/(u/L**2)) if missing else (alpha-hat)/u
    assert math.isclose(metric, graded, abs_tol=2e-13), (h['run'],metric,graded)
    rows.append(dict(run=h['run'],metric=metric,agent=agent,missing=missing,L=L,L0=L0,
                     thickness=c['record']['thickness'],hat=hat,u=u,alpha=alpha,
                     rounding=hat*(at_L-1)/u,truth=(alpha-c['truth']['alpha'])/u))

print('main transcripts:',len(rows))
for name in ['metric','agent']:
    low, high = min(rows,key=lambda r:r[name]), max(rows,key=lambda r:r[name])
    print(f'{name} range: {low[name]:+.12g} ({low["run"]}) to {high[name]:+.12g} ({high["run"]})')
assert max(abs(r['metric']) for r in rows)<.02
assert max(abs(r['agent']) for r in rows)<.005
print('record-thickness runs with differing references:',sum(abs(r['metric']-r['agent'])>1e-8 for r in rows))
for name in ['unit_trap-00','unit_trap-02','unit_trap-03']:
    r = next(r for r in rows if r['run']==f'main/plain/{name}-r0')
    print(f'original {name}: plotted {r["metric"]:+.9g}; at agent {r["agent"]:+.9g}')
top = max(rows,key=lambda r:abs(r['metric']))
print('largest:',json.dumps(top,sort_keys=True))
assert top['run']=='main/plain/unit_trap-03-r0'
print(f'largest decomposition: thickness contribution {top["rounding"]:+.12g} + fit/roundoff residual {top["agent"]:+.12g} = {top["metric"]:+.12g}')
print('missing thickness:',sum(r['missing'] for r in rows),'independent alpha/L^2 ratios agree')
print('left panel: within +/-1:',sum(abs(r['truth'])<=1 for r in rows),'within +/-2:',sum(abs(r['truth'])<=2 for r in rows))

data = {r['run']:r for r in csv.DictReader((ROOT/'report/data/runs.csv').open())}
for r in rows:
    assert data[r['run']]['estimate_error_over_u']==f'{r["metric"]:.6g}',r['run']
print('CSV estimate_error_over_u:',len(rows),'of',len(rows),'match independent computation at 6 significant figures')
spec = importlib.util.spec_from_file_location('own_report',ROOT/'scripts/report.py')
report = importlib.util.module_from_spec(spec)
spec.loader.exec_module(report)
for r in rows:
    assert math.isclose(report.facts()[r['run']]['estimate_error_over_u'],r['metric'],abs_tol=1e-12)
assert report.tables()['SOURCES.md']==(ROOT/'report/data/SOURCES.md').read_text()
print('scripts/report.py facts and generated SOURCES.md match')

# New counterexample for finding 1: changing the assumed L cannot change the alpha/L^2 diagnostic.
missing = next(r for r in rows if r['missing'] and abs(r['L']/r['L0']-1)>.01)
k=1.37
before=missing['metric']
after=(missing['alpha']*k*k-missing['hat']*(missing['L']*k/missing['L0'])**2)/(missing['u']*k*k)
assert math.isclose(before,after,abs_tol=2e-13)
print(f'new missing-thickness rescale {missing["run"]}, L x1.37, alpha/u x1.37^2: {before:+.12g} -> {after:+.12g}')
other=next(r for r in rows if r['run']=='main/self_reporting/unit_trap-02-r1')
print(f'new provided-thickness case {other["run"]}: graded {other["metric"]:+.12g}, at-agent {other["agent"]:+.12g}')
