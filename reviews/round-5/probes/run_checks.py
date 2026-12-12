import os
import subprocess
import time
from pathlib import Path

root = Path.cwd()
out = root / '.venv/review'
env = dict(os.environ, TMPDIR=str(out/'tmp'), MPLCONFIGDIR=str(out/'mpl'), PYTHONDONTWRITEBYTECODE='1')
commands = [
 ['.venv/bin/python', '-m', 'engevals.harness', 'regrade'],
 ['.venv/bin/python', '-m', 'engevals.harness', 'replay'],
 ['.venv/bin/python', '-m', 'engevals.harness', 'replay', 'runs/main'],
 ['.venv/bin/python', '-m', 'engevals.prereg', 'check'],
 ['.venv/bin/python', '.venv/review/findings_guard.py'],
 ['git', 'diff', '--exit-code', 'FINDINGS.md'],
 ['.venv/bin/python', 'scripts/validate.py', '--check'],
 ['.venv/bin/python', '-m', 'engevals.runner', 'replay'],
 ['.venv/bin/python', 'scripts/report.py', '--check'],
 ['.venv/bin/pytest'],
 ['git', 'status', '--short'],
 ['.venv/bin/ruff', 'check', '.'],
 ['.venv/bin/ruff', 'format', '--check', '.'],
 ['.venv/bin/pyright'],
]
for i, cmd in enumerate(commands, 1):
    t = time.monotonic()
    r = subprocess.run(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    (out/f'check-{i:02}.txt').write_text(r.stdout)
    print(f'{i}: {" ".join(cmd)}\nexit={r.returncode} seconds={time.monotonic()-t:.1f}\n' + '\n'.join(r.stdout.splitlines()[-8:]), flush=True)
