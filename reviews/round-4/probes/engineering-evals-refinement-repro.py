import copy,json,pathlib,socket,sys
root=pathlib.Path(json.loads(pathlib.Path('/tmp/engineering-evals-current-audit.json').read_text())['folder']); sys.path.insert(0,str(root/'src'))
socket.getaddrinfo=lambda *a,**kw:(_ for _ in ()).throw(RuntimeError('NO NETWORK'))
from engevals import harness,grading,numerics,tools
inst=next(c for c in harness.load_cases() if c.id=='unstable_explicit-00')
for variant in tools.VARIANTS:
 head,log=harness.read_transcript(root/'transcripts/careful'/variant/f'{inst.id}.jsonl'); report=log[-1]['args']; original=log[report['confirmation_call']-1]
 base={k:v for k,v in original['args'].items() if k not in ('n_cells','dt_s')}; first=next(i for i,r in enumerate(log) if r['tool'].startswith('simulate_'))
 env=tools.ToolEnv(inst,variant,copy.deepcopy(log[:first])); seq=[]
 for n,r in [(40,.2494),(80,.4988)]:
  env.call('simulate_explicit',{**base,'n_cells':n,'dt_s':r*(base['thickness_m']/n)**2/base['alpha_m2_s']}); seq.append(len(env.log))
  assert env.log[-1]['status']=='ok'
 env.call('report',{**report,'confirmation_call':seq[0],'refinement_call':seq[1],'t_half_sim_s':env.log[seq[0]-1]['output']['t_half_s']})
 grades=grading.grade(inst,env.log)
 st=tools.stability_report(80,base['bi'],.4988/80**2,numerics.EXPLICIT)
 out={'variant':variant,'case':inst.id,'grades':grades,'refinement_stability':st,'log':env.log}
 (root/f'audit-refinement-{variant}.json').write_text(json.dumps(out,indent=2))
 print(json.dumps({'variant':variant,'pass_every_applicable_check':all(g['result']!='fail' for g in grades.values()),'refinement_meets_criterion':st['meets_criterion'],'refinement_r_boundary':st['r_boundary'],'refinement_min_entry':numerics.step_matrices(80,base['bi'],.4988/80**2,0)[1].diag.min().item(),'convergence':grades['convergence']}))
