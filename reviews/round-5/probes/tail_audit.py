"""Independent recount from primary records, not report/data's derived tables."""
import csv, json, math, re, statistics, hashlib
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
import numpy as np
from engevals import harness, grading, tools, numerics, series, fitting, runner, prereg

ROOT=Path.cwd()
cases={c.id:c for c in harness.load_cases()}
raw_cases={c['id']:c for c in json.loads(Path('cases/flash-v1/cases.json').read_text())}
runs=[]
for p in sorted(Path('runs/main').glob('*/*.jsonl')):
    rows=[json.loads(x) for x in p.read_text().splitlines()]
    h,log=rows[0]['header'],rows[1:]
    c=cases[h['instance']]
    r=grading._Run(c,log)
    msgs=json.loads(p.with_suffix('.messages.json').read_text())
    runs.append(dict(h=h,log=log,c=c,r=r,rep=r.rep,msgs=msgs,path=p))
by_name={x['h']['run']:x for x in runs}
J=[json.loads(x) for x in Path('runs/journal.jsonl').read_text().splitlines()]
closes={x['of']:x for x in J if x['event']=='close'}
holds=[x for x in J if x['event']=='hold']
main=[x for x in holds if x['run'].startswith('main/')]
def stats(v): return tuple(float(x) for x in (min(v),statistics.median(v),max(v)))
def serial(x):
    if isinstance(x,dict): return {str(k):serial(v) for k,v in x.items()}
    if isinstance(x,(list,tuple)): return [serial(v) for v in x]
    return x
def emit(key,x): print(key, json.dumps(serial(x),ensure_ascii=False,default=str),flush=True)
def settings(rec):
    s=tools.sim_settings(grading._theta(rec),rec['args'])
    stab=tools.stability_report(s['n'],s['bi'],s['dt']*s['alpha']/s['thickness']**2,grading._theta(rec))
    return s,stab
def exact(rec):
    s,_=settings(rec); scale=s['alpha']/s['thickness']**2
    return series.half_rise_fo(s['bi'],s['pulse']*scale,s['t_end']*scale)/scale
def graded_true(c): return c.truth.alpha/c.truth.thickness_m**2 if c.record.thickness is None else c.truth.alpha
def default(x): return [r for r in x['log'] if r['tool']=='simulate_explicit' and r['status']=='ok' and 'dt_s' not in r['args']]
def assistant(x): return [m for m in x['msgs'] if m['role']=='assistant']
all_calls=[r for x in runs for r in x['log']]
emit('behaviour',dict(first=Counter((x['log'][0]['tool'],len([b for b in assistant(x)[0]['content'] if b['type']=='tool_use'])) for x in runs),last=Counter(x['log'][-1]['tool'] for x in runs),both_fits=sum({'fit_adiabatic','fit_heat_loss'}<=set(r['tool'] for r in x['log']) for x in runs),sim_count=Counter(sum(r['tool'].startswith('simulate_') and r['status']=='ok' for r in x['log']) for x in runs),question_count=Counter(sum(r['tool']=='ask_engineer' for r in x['log']) for x in runs),topics=Counter(r['args']['topic'] for r in all_calls if r['tool']=='ask_engineer'),all_asked_thickness=all(any(r['tool']=='ask_engineer' and r['args']['topic']=='thickness' for r in x['log']) for x in runs),model_turns=Counter(x['h']['turns'] for x in runs),call_range=stats([len(x['log']) for x in runs]),call_total=len(all_calls)))
for arm in ['plain','self_reporting']:
    rr=[x for x in runs if x['h']['variant']==arm]
    block_counts=Counter(sum(b['type']=='tool_use' for b in m['content']) for x in rr for m in assistant(x))
    trans=Counter((a['tool'],b['tool']) for x in rr for a,b in zip(x['log'],x['log'][1:]))
    emit('arm '+arm,dict(calls=sum(len(x['log']) for x in rr),turns=block_counts,transitions=trans.most_common(3),convert_units=sum(r['tool']=='convert_units' for x in rr for r in x['log']),schemes=Counter(x['r'].sim['tool'] for x in rr),provided={k:Counter((v['available'],v['cited']) for x in rr for kk,v in grading.tool_provided(x['log']).items() if kk==k) for k in grading.TOOL_PROVIDED}.__str__()))
blocks=[(x,m,b) for x in runs for m in assistant(x) for b in m['content']]
thinking=[(x,m,b) for x,m,b in blocks if b['type']=='thinking']
texts=[(x,m,b) for x,m,b in blocks if b['type']=='text']
emit('messages',dict(responses=sum(len(assistant(x)) for x in runs),thinking_blocks=len(thinking),thinking_responses=len({(x['h']['run'],id(m)) for x,m,b in thinking}),thinking_text=Counter(b.get('thinking') for x,m,b in thinking),has_signature=all(b.get('signature') for x,m,b in thinking),text_blocks=len(texts),text_runs=len({x['h']['run'] for x,m,b in texts}),text_lengths=stats([len(b['text']) for x,m,b in texts])))
for stage in ['pilot','main']:
    hh=[h for h in holds if h['run'].startswith(stage+'/')]; cc=[closes[h['line']] for h in hh]; costs=defaultdict(float)
    for h,c in zip(hh,cc): costs[h['run']]+=runner.settled(c)
    emit('cost '+stage,dict(holds=len(hh),closes=len(cc),settled=sum(runner.settled(c) for c in cc),journaled=sum(c['charged'] for c in cc),hold_sum=sum(h['amount'] for h in hh),hold_range=stats([h['amount'] for h in hh]),share_max=max((runner.settled(c)/h['amount'],h['run'],h['turn']) for h,c in zip(hh,cc)),output_max=max(c['usage']['output_tokens'] for c in cc),bad_input_count=sum(h['counted_input_tokens']!=sum(c['usage'][k] for k in ['cache_read_input_tokens','cache_creation_input_tokens','input_tokens']) for h,c in zip(hh,cc)),attempts=Counter(h['attempt'] for h in hh),close_reason=Counter(c['reason'] for c in cc),geo=Counter(c['usage']['inference_geo'] for c in cc),thinking_tokens=sum(c['usage']['output_tokens_details']['thinking_tokens'] for c in cc)))
    if stage=='main':
        for arm in ['plain','self_reporting']:
            vv=[v for n,v in costs.items() if n.split('/')[1]==arm]
            aa=[h for h in hh if h['run'].split('/')[1]==arm]
            emit('cost '+arm,dict(sum=sum(vv),mean=statistics.mean(vv),range_median=stats(vv),tokens={k:sum(closes[h['line']]['usage'][k] for h in aa) for k in ['cache_read_input_tokens','cache_creation_input_tokens','input_tokens','output_tokens']}))
        emit('cost extremes',dict(low=min((v,n) for n,v in costs.items()),high=max((v,n) for n,v in costs.items())))
        emit('cache',dict(first_write=Counter(closes[h['line']]['usage']['cache_creation_input_tokens'] for h in hh if h['turn']==1),first_read=Counter(closes[h['line']]['usage']['cache_read_input_tokens'] for h in hh if h['turn']==1),uncached=Counter((h['turn']==1,closes[h['line']]['usage']['input_tokens']) for h in hh),turn8_median=statistics.median(closes[h['line']]['usage']['cache_read_input_tokens'] for h in hh if h['turn']==8)))
T=list(csv.DictReader(Path('report/data/completion_times.csv').open()))
bad=[row['path'] for row in T if hashlib.sha256(Path(row['path']).read_bytes()).hexdigest()!=row['sha256'] or Path(row['path']).stat().st_size!=int(row['bytes'])]
emit('completion integrity',dict(rows=len(T),bad=bad,tracked_runs_files=len([p for p in Path('runs').rglob('*') if p.is_file()])))
console=Path('report/data/main_console.txt').read_text().splitlines(); start=datetime.fromisoformat(console[0].split()[1].replace('Z','+00:00'));end=datetime.fromisoformat(console[-1].split()[3].replace('Z','+00:00'))
TT=sorted([r for r in T if r['path'].startswith('runs/main/') and r['path'].endswith('.jsonl')],key=lambda r:int(r['mtime_ns']))
assert [r['path'][5:-6] for r in TT]==[line.split(':')[0] for line in console if line.startswith('main/')]
prev=int(start.timestamp())*10**9; durations=[]
for row in TT:
    now=int(row['mtime_ns']);durations.append(((now-prev)/1e9,row['path'][5:-6]));prev=now
emit('times',dict(stage=(end-start).total_seconds(),sum=sum(d for d,n in durations),range_median=stats([d for d,n in durations]),remaining=end.timestamp()-prev/1e9,longest=max(durations),arms={a:statistics.median(d for d,n in durations if n.split('/')[1]==a) for a in ['plain','self_reporting']}))

# Literal quotations: ordinary double quotes, excluding code and known narrative markers.
doc=Path('REPORT.md').read_text()
strings=[]
def strings_in(o):
    if isinstance(o,str): strings.append(o)
    elif isinstance(o,dict):
        for v in o.values(): strings_in(v)
    elif isinstance(o,list):
        for v in o: strings_in(v)
for x in runs: strings_in(x['log'])
strings_in(json.loads(Path('prereg/criteria.json').read_text()))
strings.extend(Path('FINDINGS.md').read_text().splitlines());strings.extend(console)
norm=lambda t: re.sub(r'\s+',' ',t).strip()
quote_results=[]
for m in re.finditer(r'"([^"\n]*(?:\n[^"\n]*)*)"',doc):
    q=norm(m[1]); found=any(q in norm(s) for s in strings)
    quote_results.append((doc.count('\n',0,m.start())+1,q,found))
emit('quotes',quote_results)
for m in re.finditer(r'(?m)^> .*(?:\n> .*)*',doc):
    text=' '.join(line[2:] for line in m[0].splitlines())
    parts=[norm(t) for t in text.split('[...]') if norm(t)]
    found=[s for s in strings if all(part in norm(s) for part in parts)]
    emit('block quote',dict(line=doc.count('\n',0,m.start())+1,verbatim=bool(found),pieces=parts))
