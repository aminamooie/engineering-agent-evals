import json,math,httpx2
from engevals import runner,harness
attempts=[]
for stop in ['tool_use','max_tokens']:
    raw=runner.tool_use_stream('report',{},10,'fake').decode();parts=[]
    for line in raw.splitlines():
        if line.startswith('data: '):
            e=json.loads(line[6:])
            if e['type']=='content_block_delta':e['delta']['partial_json']='{"outcome": broken}'
            if e['type']=='message_delta':e['delta']['stop_reason']=stop
            line='data: '+json.dumps(e)
        parts.append(line)
    body=('\n'.join(parts)+'\n\n').encode();sent=[]
    def handler(req):
        if req.url.path.endswith('/count_tokens'):return httpx2.Response(200,json={'input_tokens':10})
        sent.append(1)
        return httpx2.Response(200,headers={'content-type':'text/event-stream'},content=body)
    ledger=runner.Ledger(None,math.inf)
    with runner.make_client(httpx2.MockTransport(handler),api_key='fake') as client:
        out=runner.run_one(client,harness.load_cases()[0],'plain','x',ledger,lambda _:None)
    print('model_stop',stop,'ending',out.ending,'error',out.error,'recorded_turns',out.turns,'paid_requests',len(sent),'log',out.log,'holds',sum(r['event']=='hold' for r in ledger.rows))
