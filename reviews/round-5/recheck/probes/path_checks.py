"""Original replay counterexamples plus per-path/order and alias cases; offline only."""
import json
import os
import shlex
import shutil
import subprocess
from pathlib import Path

from engevals import harness

ROOT = Path.cwd()
BASE = ROOT / '.venv/recheck/paths'
if BASE.exists():
    shutil.rmtree(BASE)
BASE.mkdir(parents=True, exist_ok=True)
good = BASE / 'good.jsonl'
shutil.copyfile(ROOT / 'runs/main/plain/unstable_explicit-00-r1.jsonl', good)
bad = BASE / 'bad.jsonl'
bad.write_text('{not json}\n')
empty = BASE / 'empty'
empty.mkdir(exist_ok=True)
none = BASE / 'no-transcripts'
none.mkdir(exist_ok=True)
(none / 'note.jsonl').write_text('{"event":"hold","line":1}\n')
missing = BASE / 'missing'
link = BASE / 'link.jsonl'
if not link.is_symlink():
    link.symlink_to('good.jsonl')
sub = BASE / 'sub'
sub.mkdir(exist_ok=True)
parent = sub / '..' / 'good.jsonl'
folder_link = BASE / 'folder-link'
if not folder_link.is_symlink():
    folder_link.symlink_to('sub', target_is_directory=True)
logs = []
count = 0

def command(label, paths, expected, replayed=None, verb='replay'):
    global count
    args = ['.venv/bin/python', '-m', 'engevals.harness', verb, *map(str, paths)]
    p = subprocess.run(args, text=True, capture_output=True)
    full = p.stdout + p.stderr
    logs.append('$ ' + shlex.join(args) + '\n' + full + f'exit={p.returncode}\n')
    short = full.strip().splitlines()[-1] if full.strip() else '(no output)'
    print(f'{label}: exit={p.returncode}; {short}', flush=True)
    assert p.returncode == expected, logs[-1]
    if replayed is not None:
        assert p.stdout == f'replay: all transcripts match ({replayed} replayed)\n'
    elif expected == 2:
        assert not p.stdout
    count += 1

# The prior review's in-process counterexample, preserving its three selections.
import contextlib
import io
for label, paths in [('bad only', [bad]), ('good + bad', [good,bad]), ('good + empty directory', [good,empty])]:
    stdout, stderr = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        try:
            code = harness.main(['replay', *map(str, paths)])
        except SystemExit as exc:
            code = exc.code
    print('original:', label, 'exit', code, stdout.getvalue().strip(), flush=True)
    assert code == 2 and not stdout.getvalue()

# Original relative/absolute CLI reproduction.
original = Path('runs/main/plain/unstable_explicit-00-r1.jsonl')
command('original relative + absolute', [original, ROOT / original], 0, 1)

# New finding 2 counterexamples: every kind alone, and both orders next to good.
for label, invalid in [('bad',bad), ('empty',empty), ('folder-without-transcript',none), ('missing',missing)]:
    for suffix, paths in [('alone',[invalid]), ('after good',[good,invalid]), ('before good',[invalid,good])]:
        command(label+' '+suffix, [p.relative_to(ROOT) for p in paths], 2)
allpaths = [good, none, bad, empty, missing]
for i in range(len(allpaths)):
    command(f'all five rotated {i}', [p.relative_to(ROOT) for p in allpaths[i:]+allpaths[:i]], 2)
command('all five reversed', [p.relative_to(ROOT) for p in reversed(allpaths)], 2)
command('path with regrade', [good.relative_to(ROOT)], 2, verb='regrade')

# New finding 4 counterexamples: symbolic links, .., folder plus child, first spelling.
aliases = [good.relative_to(ROOT), good, link.relative_to(ROOT), parent.relative_to(ROOT)]
command('relative + absolute + symlink + ..', aliases, 0, 1)
command('all aliases reversed', list(reversed(aliases)), 0, 1)
command('folder + child', [BASE.relative_to(ROOT), good.relative_to(ROOT)], 0, 1)
command('child + folder', [good.relative_to(ROOT), BASE.relative_to(ROOT)], 0, 1)
selected = harness.transcripts_under(aliases)
assert selected == [aliases[0]], selected
print('first spelling kept:', [str(p) for p in selected], flush=True)

# Distinct physical files are not collapsed just because their bytes agree.
second = BASE / 'second.jsonl'
shutil.copyfile(good, second)
command('two distinct files', [good.relative_to(ROOT), second.relative_to(ROOT)], 0, 2)

# A real discrepancy is still executed and refused after alias deduplication.
rows = [json.loads(line) for line in second.read_text().splitlines()]
fit = next(r for r in rows[1:] if r['tool'].startswith('fit_') and r['status']=='ok')
fit['output']['alpha_m2_s'] *= 1.001
second.write_text(''.join(json.dumps(r)+'\n' for r in rows))
command('changed fit output', [second.relative_to(ROOT)], 1)
(ROOT / '.venv/recheck/path-commands.txt').write_text('\n'.join(logs))
print(f'CLI cases passed: {count}; original in-process cases passed: 3', flush=True)
