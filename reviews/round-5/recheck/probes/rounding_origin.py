"""Trace the maximum residual's thickness through the conversion tool and agent's later calls."""
import json
from pathlib import Path

from engevals import harness, tools

case=next(c for c in harness.load_cases() if c.id=='unit_trap-03')
log=[json.loads(s) for s in Path('runs/main/plain/unit_trap-03-r0.jsonl').read_text().splitlines()][1:]
conversion=next(r for r in log if r['tool']=='convert_units')
env=tools.ToolEnv(case,tools.PLAIN)
raw=env._convert_units(conversion['args'])
public=env.call('convert_units',conversion['args'])
assert raw['value']==case.oracle.thickness_m
assert public['value']==conversion['output']['value']
print('record:',case.record.thickness,case.record.thickness_unit)
print('exact conversion:',raw)
print('replayed public convert_units output:',public)
for r in log:
    if r['tool'] in ['fit_adiabatic','fit_heat_loss','report']:
        print('seq',r['seq'],r['tool'],'thickness_m:',r['args']['thickness_m'])
        assert r['args']['thickness_m']==public['value']
print('tool bound rounds to',tools.SIG_DIGITS,'significant digits before the agent receives the conversion')
print('REPORT.md:89 attribution to agent rounding is unsupported; the tool already returned that rounded number')
