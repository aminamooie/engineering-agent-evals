import numpy as np
from scipy.integrate import quad
from engevals import series,numerics
max_bc=0.;max_coeff=0.
for bi in [.000001,.01,.1,.5,2,10,20]:
    roots=series.eigenvalues(bi,60);a=series.coefficients(bi,roots)
    for b,weight in zip(roots,a,strict=True):
        phi=lambda x:np.cos(b*x)+bi/b*np.sin(b*x)
        derivative_end=-b*np.sin(b)+bi*np.cos(b)
        max_bc=max(max_bc,abs(derivative_end+bi*phi(1))/max(1,abs(b)))
        norm=quad(lambda x:phi(x)**2,0,1,epsabs=1e-12)[0]
        max_coeff=max(max_coeff,abs(phi(1)/norm-weight))
print('independent_robin_BC_max_normalized_residual=',max_bc)
print('independent_eigenfunction_norm_coefficient_max_abs_difference=',max_coeff)
err=0.
for n in [4,40,160]:
    w=np.ones(n+1)/n;w[0]/=2;w[-1]/=2
    for bi in [0.,.3,20.]:
        target=np.zeros(n+1);target[[0,-1]]=-bi
        err=max(err,float(np.max(np.abs(w@numerics.operator(n,bi).dense()-target))))
print('halfcell_energy_operator_max_abs_residual=',err)
print('current_num_end_vs_requested=',numerics.run(40,.000625,.03001).fo[-1],.03001)
