import math
from engevals import harness,instances
cs=harness.load_cases();bad=[];field_error={};covered=[]
for idx,c in enumerate(cs):
    k=int(c.id.rsplit('-',1)[1]);r=instances.build_one(c.family,k)
    for name in ['record','truth','revision','outage','engineer','engineer_thickness_m']:
        if getattr(c,name)!=getattr(r,name):bad.append((c.id,name))
    old,new=c.oracle,r.oracle
    for model, vals in old.intervals.items():
        for j,(a,b) in enumerate(zip(vals,new.intervals[model],strict=True)):
            rel=abs(a-b)/abs(a);field_error['interval']=max(field_error.get('interval',0),rel)
            if not math.isclose(a,b,rel_tol=2e-4):bad.append((c.id,model,j,a,b))
        rel=abs(old.sigma[model]/new.sigma[model]-1);field_error['sigma']=max(field_error.get('sigma',0),rel)
        if rel>2e-4:bad.append((c.id,model,'sigma',rel))
    field_error['disc']=max(field_error.get('disc',0),abs(old.discretization/new.discretization-1))
    if not math.isclose(old.discretization,new.discretization,rel_tol=2e-4):bad.append((c.id,'disc'))
    truth=c.truth.alpha*(old.thickness_m/c.truth.thickness_m)**2
    if any(lo-hat*old.discretization<=truth<=hi+hat*old.discretization for hat,lo,hi in old.intervals.values()):covered.append(c.id)
    if (idx+1)%5==0:print('rebuilt',idx+1,'of',len(cs),'bad_so_far',bad,flush=True)
print('rebuilt_all_oracles_bad=',bad,'max_relative_difference=',field_error,'truth_covered=',len(covered),'of',len(cs),flush=True)
