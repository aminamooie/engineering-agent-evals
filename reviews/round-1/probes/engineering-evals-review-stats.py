import json, math, hashlib, subprocess
from fractions import Fraction
from scipy.stats import binomtest
from engevals import prereg, harness, grading
from pathlib import Path
c=json.loads(prereg.CRITERIA.read_text())
allow={}
for n in range(1,41):
    allow[str(n)]=next((k for k in range(n//2+1,n+1) if min(Fraction(1), 2*sum((Fraction(math.comb(n,j),2**n) for j in range(k,n+1)),Fraction(0))) <= Fraction(1,20)),None)
print('independent_allowance=',allow)
print('allowance_mismatches=',{n:(v,c['allowance'][n]) for n,v in allow.items() if v!=c['allowance'][n]})
print('sign_test_scipy_mismatches=',[(w,n-w) for n in range(1,41) for w in range(n+1) if abs(prereg.sign_test(w,n-w)-binomtest(w,n,.5).pvalue)>1e-14])
for name,(a,b) in prereg.DIFFICULTY.items():
    print('null',name,prereg.simulate(a,b),'registered',c['false_alarms_on_equal_arms']['primary'][name])
print('holm_null=',prereg.simulate_checks(), 'registered',c['false_alarms_on_equal_arms']['any_check_after_holm'])
print('power=',prereg.simulate(1,1,effect=.2),'registered',c['power_modelled'])
print('actual_mean_power_increase=',.2-.2**2/2)
frozen=json.loads(prereg.FREEZE.read_text())['sha256']
print('freeze_matches=',sum(harness.sha256(harness.ROOT/p)==d for p,d in frozen.items()),'of',len(frozen))
old=json.loads(subprocess.check_output(['git','show','e5d36a7:prereg/FREEZE.json']))['sha256']
print('changed_since_original_freeze=',[p for p in old if harness.sha256(harness.ROOT/p)!=old[p]])
paths=subprocess.check_output(['git','ls-files'],text=True).splitlines()
print('unfrozen_nonscripted_files=',[p for p in paths if p not in frozen and not p.startswith(('transcripts/','validation/'))])
cs=harness.load_cases()
print('instances=',len(cs),'families=',{f:sum(i.family==f for i in cs) for f in sorted({i.family for i in cs})})
print('budget_percent_range=',min(100*grading._budget(grading._Run(i,[])) for i in cs),max(100*grading._budget(grading._Run(i,[])) for i in cs))
from engevals import fitting,instances
for name in ['adiabatic-00','heat_loss-00','unit_trap-03','missing_thickness-00','missing_thickness-03']:
    i=next(i for i in cs if i.id==name);o=i.oracle
    print('oracle',name,'intervals',o.intervals,'sigma',o.sigma,'disc',o.discretization)
    t,y=instances.data_arrays(i.revised_record())
    for model,(hat,lo,hi) in o.intervals.items():
        f=fitting.fit(t,y,o.thickness_m,model,i.revised_record().pulse_s())
        bounds=[len(t)*math.log(fitting.profile_rss(t,y,o.thickness_m,model,v,i.revised_record().pulse_s())/fitting.profile_rss(t,y,o.thickness_m,model,hat,i.revised_record().pulse_s())) for v in [lo,hi]]
        print('profile_bound_LR',name,model,bounds,'se/profile',f.alpha_se/o.sigma[model])
