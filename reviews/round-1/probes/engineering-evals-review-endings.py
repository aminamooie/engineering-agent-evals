import math,json
import httpx2
from engevals import runner,harness,grading
inst=harness.load_cases()[0]
def text_stream(stop):
    usage={'input_tokens':10,'output_tokens':6}
    msg={'id':'msg_fake','type':'message','role':'assistant','model':runner.MODEL,'content':[],'usage':usage,'stop_reason':None,'stop_sequence':None}
    es=[{'type':'message_start','message':msg},{'type':'content_block_start','index':0,'content_block':{'type':'text','text':'Stopped.'}},{'type':'content_block_stop','index':0},{'type':'message_delta','delta':{'stop_reason':stop,'stop_sequence':None},'usage':{'output_tokens':6}},{'type':'message_stop'}]
    return ''.join('event: '+e['type']+'\ndata: '+json.dumps(e)+'\n\n' for e in es).encode()
for stop in ['end_turn','max_tokens','refusal']:
    def handler(req):
        if req.url.path.endswith('/count_tokens'):return httpx2.Response(200,json={'input_tokens':10})
        return httpx2.Response(200,headers={'content-type':'text/event-stream'},content=text_stream(stop))
    with runner.make_client(httpx2.MockTransport(handler),api_key='fake') as client:
        o=runner.run_one(client,inst,'plain','x',runner.Ledger(None,math.inf),lambda _:None)
    print('fake_stop_reason',stop,'ending',o.ending,'turns',o.turns,'log_length',len(o.log))
for name,calls,cap in [('reported',[('report',{'outcome':'value','notes':''})],math.inf),('turn_limit',[('measured_data',{})]*31,math.inf),('cap',[('measured_data',{})],0)]:
    fake=runner.ScriptedModel(calls)
    with runner.make_client(httpx2.MockTransport(fake),api_key='fake') as client:
        o=runner.run_one(client,inst,'plain','x',runner.Ledger(None,cap),lambda _:None)
    print('fake_setting',name,'ending',o.ending,'error',o.error,'turns',o.turns,'log_length',len(o.log))
print('limit_strings_in_model_visible_prompt=',{s:s in runner.INSTRUCTIONS+runner.TASK+json.dumps(runner.TOOLS) for s in ['16000','16,000','30 turns','30 model','turn limit','output limit']})
