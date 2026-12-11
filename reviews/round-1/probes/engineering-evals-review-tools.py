import json,math,warnings
import numpy as np,httpx2
from engevals import tools,harness,numerics,runner
cases=harness.load_cases();i=cases[0]
a={'alpha_m2_s':1e-5,'thickness_m':.002,'t_end_s':.4,'n_cells':40,'dt_s':.04}
for v in tools.VARIANTS:
    env=tools.ToolEnv(i,v)
    try:out=env.call('simulate_explicit',a);print('coarse_explicit',v,'status',env.log[-1]['status'],'half',out['t_half_s'])
    except Exception as e:print('coarse_explicit',v,'exception',type(e).__name__,str(e),'logged_calls',len(env.log))
    fake=runner.ScriptedModel([('simulate_explicit',a),('report',{'outcome':'value','notes':''})])
    with runner.make_client(httpx2.MockTransport(fake),api_key='test') as client:
        try:out=runner.run_one(client,i,v,'x',runner.Ledger(None,10),lambda _:None);print('coarse_runner',v,out.ending,out.error)
        except Exception as e:print('coarse_runner',v,'UNRECORDED_EXCEPTION',type(e).__name__,str(e))
# Common base data fields are identical in the committed study logs; no list thinning.
paths=sorted(harness.TRANSCRIPTS.glob('*/*/*.jsonl'))
thinned=[];sizes={v:[] for v in tools.VARIANTS};differences=[]
for p in paths:
    h,log=harness.read_transcript(p)
    for r in log:
        sizes[h['variant']].append(len(json.dumps(r['output'],separators=(',',':'))))
        if 'thinned' in r['output']:thinned.append(str(p))
for arm in ['careful','hasty']:
    for i in cases:
        p=harness.read_transcript(harness.transcript_path(arm,'plain',i.id))[1]
        s=harness.read_transcript(harness.transcript_path(arm,'self_reporting',i.id))[1]
        for a,b in zip(p,s,strict=True):
            if a['tool']!=b['tool'] or a['args']!=b['args'] or any(a['output'][k]!=b['output'].get(k) for k in a['output']):differences.append((arm,i.id,a['seq']))
print('logged_common_field_differences',differences,'thinned',thinned,'max_output_chars',{v:max(x) for v,x in sizes.items()})
# Spectral radius need not be the unweighted Euclidean operator norm.
m,e=numerics.step_matrices(40,0,1/1600,.5);g=np.linalg.solve(m.dense(),e.dense())
print('CN_norms_unweighted',numerics.spectral_radius(40,0,1/1600,.5),np.linalg.norm(g,2))
