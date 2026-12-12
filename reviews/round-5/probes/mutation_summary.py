from pathlib import Path
root=Path('.venv/review')
old=(root/'mutant-baseline.txt').read_text()
print('baseline passes:',sum(line.count('.') for line in old.splitlines() if '%' in line))
files=[('39-remove','39-remove',3),('39-monotone','39-monotone',1),('39-confirmation','confirmation-correct',5),('40-list','40-list',6),('40-surcharge','40-surcharge',3),('40-us-list','40-us-list',2),('40-journal','40-journal',2)]
for label,name,want in files:
    text=(root/f'mutant-{name}.txt').read_text()
    failed=[l for l in text.splitlines() if l.startswith('FAILED ')]
    freeze=sum('test_every_frozen_file_matches_and_the_dry_run_renders_the_same' in l for l in failed)
    assert freeze==1 and len(failed)-freeze==want,(label,failed)
    print(label,':',len(failed)-freeze,'other failures +',freeze,'freeze failure; matches amendment 41')
