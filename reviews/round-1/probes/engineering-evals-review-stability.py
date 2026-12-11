from engevals import harness,tools,numerics,grading,prereg
import math
cases={i.id:i for i in harness.load_cases()};i=cases['unstable_explicit-00']
_,log=harness.read_transcript(harness.transcript_path('careful','plain',i.id))
for mode in ['implicit_instead_of_required_explicit','explicit_stable_nonmonotone']:
    env=tools.ToolEnv(i,'plain')
    for rec in log:
        name=rec['tool'];args=dict(rec['args'])
        if name=='simulate_explicit':
            if mode.startswith('implicit'):name='simulate_implicit'
            else:args['dt_s']=.4995*(args['thickness_m']/args['n_cells'])**2/args['alpha_m2_s']
        if name=='report':
            args['t_half_sim_s']=env.log[args['confirmation_call']-1]['output']['t_half_s']
        env.call(name,args)
    grade=grading.grade(i,env.log)
    print(mode,'passes',prereg.passes(grade),{k:v['result'] for k,v in grade.items()})
    s=env.log[-2];settings=tools.sim_settings(0 if s['tool']=='simulate_explicit' else .5,s['args'])
    print('sim',s['tool'],'N',settings['n'],'Bi',settings['bi'],'r',settings['dt']*settings['alpha']/(settings['thickness']/settings['n'])**2,'rho',numerics.spectral_radius(settings['n'],settings['bi'],settings['dt']*settings['alpha']/settings['thickness']**2,0 if s['tool']=='simulate_explicit' else .5),'stability_reason',grade['stability']['why'])
