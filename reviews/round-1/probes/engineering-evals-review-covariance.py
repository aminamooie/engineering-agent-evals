import math
import numpy as np
from engevals import harness,fitting,instances,series
bad=[]
for i in harness.load_cases():
    t,y=instances.data_arrays(i.revised_record());L=i.oracle.thickness_m;pulse=i.revised_record().pulse_s()
    for model in i.oracle.intervals:
        f=fitting.fit(t,y,L,model,pulse)
        if model=='adiabatic':
            x=np.array([math.log(f.alpha),f.amplitude]);resid=lambda z:series.rise(t,math.exp(z[0]),L,0,pulse,z[1])-y
        else:
            x=np.array([math.log(f.alpha),f.bi,f.amplitude]);resid=lambda z:series.rise(t,math.exp(z[0]),L,z[1],pulse,z[2])-y
        J=fitting._jacobian(resid,x);r=resid(x);C=(r@r)/(len(t)-len(x))*np.linalg.inv(J.T@J)
        correct_alpha_se=f.alpha*math.sqrt(C[0,0]);correct_corr=C/np.sqrt(np.outer(np.diag(C),np.diag(C)))
        ratio=f.alpha_se/correct_alpha_se
        d=float(np.abs(f.correlation-correct_corr).max())
        if abs(ratio-1)>.01 or d>.01:
            bad.append((i.id,model,ratio,d,f.correlation.tolist(),correct_corr.tolist(),float(np.linalg.cond(J.T@J))))
print('bad_covariance_cases=',len(bad))
for row in bad:print(row)
