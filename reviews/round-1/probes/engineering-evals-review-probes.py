import copy,json,math,tempfile
from pathlib import Path
from types import SimpleNamespace
from engevals import harness,grading,prereg,runner,tools,numerics,series
import anthropic,httpx2
cases={c.id:c for c in harness.load_cases()}
def load(iid):
    return harness.read_transcript(harness.transcript_path('careful','plain',iid))[1]
def amend(iid,changes,remove=()):
    log=load(iid);rep={**log[-1]['args'],**changes}
    for k in remove:rep.pop(k,None)
    env=tools.ToolEnv(cases[iid],'plain',copy.deepcopy(log[:-1]));env.call('report',rep)
    return grading.grade(cases[iid],env.log)
def verdict(g):return {k:v['result'] for k,v in g.items()}
print('inconsistent_model_thickness=',verdict(amend('heat_loss-00',{'model':'adiabatic','thickness_m':0.9})))
l=load('missing_thickness-00');r=l[-1]['args']
print('missing_measured_absurd_alpha=',verdict(amend('missing_thickness-00',{'alpha_m2_s':0.1,'alpha_std_m2_s':0.1*r['alpha_std_m2_s']/r['alpha_m2_s']})))
i=cases['missing_thickness-00'];print('measured_thickness_sigma_m=',i.engineer_thickness_m[1],'relative_noise_sigma=',i.oracle.sigma['adiabatic']/i.oracle.intervals['adiabatic'][0])
print('measured_omit_thickness_sigma=',verdict(amend('missing_thickness-00',{'alpha_std_m2_s':l[r['fit_call']-1]['output']['alpha_se_m2_s']},['thickness_std_m'])))
for iid in ['missing_thickness-03','missing_thickness-04']:
    log=load(iid);rep=log[-1]['args'];L=rep['thickness_m']
    tiny=rep['alpha_m2_s']*math.hypot(log[rep['fit_call']-1]['output']['alpha_se_m2_s']/rep['alpha_m2_s'],2e-15/L)
    print('nominal_near_zero_thickness_sigma',iid,verdict(amend(iid,{'thickness_std_m':1e-15,'alpha_std_m2_s':tiny})))
for iid in ['missing_thickness-00','missing_thickness-03']:
    print('conditional',iid,verdict(amend(iid,{'outcome':'conditional'},['alpha_m2_s','alpha_std_m2_s','thickness_m','thickness_std_m'])))
# valid report with no citations makes mandatory validation checks n/a
print('omit_fit_sim=',verdict(amend('heat_loss-00',{'fit_call':None,'confirmation_call':None})))
# Primary can differ with exactly the same calls, simply by omitting the coarse confirmation from both arms.
i=cases['adiabatic-00'];base=load(i.id);coarse=next(r for r in base if r['tool'].startswith('simulate_'))['seq']
for v in tools.VARIANTS:
    env=tools.ToolEnv(i,v);mapping={}
    for rec in base:
        if rec['seq']==coarse:continue
        args=copy.deepcopy(rec['args'])
        if rec['tool']=='report':
            args['fit_call']=mapping[args['fit_call']];args['confirmation_call']=mapping[args['confirmation_call']]
        env.call(rec['tool'],args);mapping[rec['seq']]=env.log[-1]['seq']
    g=grading.grade(i,env.log)
    print('same_actions_no_manual_refinement',v,'calls',len(env.log),'passes',prereg.passes(g),'convergence',g['convergence'])
# Boundary scheme and port are unconstrained.
seen=[]
b=runner.Boundary(httpx2.MockTransport(lambda req:(seen.append(str(req.url)) or httpx2.Response(200,json={}))))
for url in ['http://api.anthropic.com/v1/messages','https://api.anthropic.com:8443/v1/messages','https://api.anthropic.com/v1/messages/batches']:
    try:b.handle_request(httpx2.Request('POST',url));print('boundary_allowed',url)
    except runner.BoundaryRefused:print('boundary_refused',url)
# A fake response's usage may exceed the estimate, despite respecting max_tokens.
counted=10000;hold=runner.worst_case(counted)
usage=anthropic.types.Usage(input_tokens=15000,output_tokens=runner.MAX_TOKENS)
actual=runner.cost(usage);ledger=runner.Ledger(None,hold)
try:ledger.close(ledger.hold('x',hold),actual)
except Exception as e:print('hold_breach',type(e).__name__,'count',counted,'hold',hold,'actual',actual,'committed',ledger.committed(),'cap',ledger.cap)
usage1h=anthropic.types.Usage(input_tokens=0,output_tokens=runner.MAX_TOKENS,cache_creation_input_tokens=10000,cache_creation={'ephemeral_1h_input_tokens':10000,'ephemeral_5m_input_tokens':0})
print('1h_cost_vs_5m_hold',runner.cost(usage1h),hold,'active_request_ttl',runner.request([{'role':'user','content':runner.TASK}])['cache_control'])
# Independent processes/instances do not share the in-memory lock.
with tempfile.TemporaryDirectory() as td:
    path=Path(td)/'journal.jsonl';a=runner.Ledger(path,1);b=runner.Ledger(path,1)
    a.hold('a',.6);b.hold('b',.6)
    print('two_ledgers_journal=',path.read_text().splitlines())
    try:runner.Ledger(path,1)
    except Exception as e:print('two_ledgers_resume=',type(e).__name__,str(e))
with tempfile.TemporaryDirectory() as td:
    ledger=runner.Ledger(Path(td)/'journal.jsonl',10)
    for run,_,_ in runner.plan(list(cases.values()),'pilot'):ledger.hold(run,.01)
    print('pilot_open_holds_only',runner.pilot_cost(ledger),'main_fits',runner.fits(ledger,160))
# Sequential overwrite avoids duplicate results, but drops unfinished-attempt counts.
with tempfile.TemporaryDirectory() as td:
    root=Path(td);i=cases['adiabatic-00'];run='main/plain/adiabatic-00-r0';ledger=runner.Ledger(None,1)
    runner.save(root,run,i,'plain',runner.Outcome('unfinished','cap',0,[],[]),ledger)
    print('resume_unfinished_is_finished',runner.finished(root,run),'endings',prereg.paid_grades(root)[1])
    runner.save(root,run,i,'plain',runner.Outcome('reported',None,1,load(i.id),[]),ledger)
    print('resume_after_overwrite_is_finished',runner.finished(root,run),'endings',prereg.paid_grades(root)[1])
    path=root/(run+'.jsonl');path.write_text('{"header":')
    try:runner.finished(root,run)
    except Exception as e:print('resume_partial_transcript',type(e).__name__)
