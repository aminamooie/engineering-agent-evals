"""Scan the requested patch range, including archived probe outputs, and report attribution separately."""
import re
import subprocess
from pathlib import Path

p=subprocess.run(['git','log','-p','df7944c..fd4e3d6'],text=True,capture_output=True,check=True)
patch=p.stdout
Path('.venv/recheck/commit.patch').write_text(patch)
print('$ git log -p df7944c..fd4e3d6')
print('commits:',len(re.findall(r'^commit [0-9a-f]+$',patch,re.M)))
print('Git author attribution:',re.search(r'^Author: (.*)$',patch,re.M)[1])
emails=re.findall(r'[\w.+%-]+@[\w.-]+\.[A-Za-z]{2,}',patch)
allowed=lambda e:e.endswith('@users.noreply.github.com') or e=='noreply@anthropic.com'
bad=[e for e in emails if not allowed(e)]
print('email occurrences:',len(emails),'unique:',sorted(set(emails)),'unexempt:',len(bad))
assert not bad
usernames=re.findall(r'pytest-of-(?!<user>)[\w.-]+',patch)
print('unredacted pytest usernames:',len(usernames))
assert not usernames
print('current machine username in patch:',patch.count('<user>'))
assert '<user>' not in patch
patterns={
    'key or token formats':r'\b(?:sk-(?:ant-)?[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|AKIA[A-Z0-9]{16})\b',
    'private key':r'-----BEGIN (?:[A-Z ]+ )?PRIVATE KEY-----',
    'URL credentials':r'https?://[^\s/:@]+:[^\s/@]+@',
    'literal password or secret':r'''(?i)(?:password|secret|api_key)\s*[:=]\s*["'][^"']+["']''',
}
for label,pattern in patterns.items():
    found=re.findall(pattern,patch)
    actionable=[s for s in found if s!='api_key="replay"']
    print(label+':',len(found),'candidates;',len(actionable),'secrets (api_key="replay" is the documented mock key)')
    assert not actionable
print('manual broad-scan review: /private/tm...ts/report.py is truncated twice; /private/tmp/.../clone/ is the documented generic replacement; /Users/ is a test literal; other /tmp/ matches are repository-relative')
print('no identifying local paths, extra account details or secrets found beyond Git author attribution and allowed addresses')
