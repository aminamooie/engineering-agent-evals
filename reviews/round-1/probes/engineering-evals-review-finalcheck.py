import json,math
from pathlib import Path
from engevals import harness,grading,runner
root=Path('/tmp/engineering-evals-review-arms');changes=[];large=[]
for p in sorted(root.glob('*/*/*.jsonl')):
    original=harness.TRANSCRIPTS/p.relative_to(root)
    if p.read_bytes()!=original.read_bytes():
        changes.append(str(p.relative_to(root)))
        h,l=harness.read_transcript(p);ho,lo=harness.read_transcript(original)
        if not harness.same(l,lo):large.append(str(p.relative_to(root)))
print('arms_scratch_transcripts=',len(list(root.glob('*/*/*.jsonl'))),'raw_changes=',changes,'outside_replay_tolerance=',large)
print('arms_scratch_regrade=',harness.regrade(harness.load_cases(),root))
for v in ['plain','self_reporting']:
    gs=json.loads((root/'grades.json').read_text())
    careful=[g for k,g in gs.items() if k.startswith('careful/'+v+'/')]
    hasty=[g for k,g in gs.items() if k.startswith('hasty/'+v+'/')]
    print(v,'careful_all_applicable_pass',sum(all(x['result']!='fail' for x in g.values()) for g in careful),'of',len(careful),'hasty_any_failure',sum(any(x['result']=='fail' for x in g.values()) for g in hasty),'of',len(hasty))
ledger=runner.Ledger(None,float('nan'));ledger.hold('x',1000000)
print('nonfinite_cap_accepted=',ledger.cap,'committed=',ledger.committed())
