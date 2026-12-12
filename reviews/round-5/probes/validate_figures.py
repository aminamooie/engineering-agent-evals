import importlib.util
from pathlib import Path
root=Path.cwd();out=root/'.venv/review/validation'
s=importlib.util.spec_from_file_location('validate_review',root/'scripts/validate.py')
m=importlib.util.module_from_spec(s);s.loader.exec_module(m);m.plots(out)
for p in sorted((root/'validation').glob('*.png')):
    print(p.name,'identical=',p.read_bytes()==(out/p.name).read_bytes())
