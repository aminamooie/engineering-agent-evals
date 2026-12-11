from engevals import harness, tools, grading, numerics
c={i.id:i for i in harness.load_cases()}['unstable_explicit-00']
_,log=harness.read_transcript(harness.transcript_path('careful','plain',c.id))
e=tools.ToolEnv(c,'plain')
for rec in log:
    a=dict(rec['args'])
    if rec['tool']=='simulate_explicit':
        a['n_cells']*=2
        a['dt_s']=.4988*(a['thickness_m']/a['n_cells'])**2/a['alpha_m2_s']
    if rec['tool']=='report':
        a['confirmation_call']-=1
        a['t_half_sim_s']=e.log[a['confirmation_call']-1]['output']['t_half_s']
    e.call(rec['tool'],a)
g=grading.grade(c,e.log)
a=e.log[e.log[-1]['args']['confirmation_call']-1]['args']
print('failures', {k:v for k,v in g.items() if v['result']=='fail'})
print('convergence',g['convergence'])
print('rho',numerics.spectral_radius(a['n_cells'],a['bi'],a['dt_s']*a['alpha_m2_s']/a['thickness_m']**2,0),'N',a['n_cells'])
