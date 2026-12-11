import json,os,socket,tempfile
from pathlib import Path
from unittest.mock import patch
import httpx2
from engevals import runner
renewals=[]
def fake_post(self,url,*args,**kwargs):
    renewals.append((str(url),type(self._transport).__name__,isinstance(self._transport,runner.Boundary)))
    return httpx2.Response(200,json={'access_token':'renewed-fake','expires_in':3600,'token_type':'bearer'},request=httpx2.Request('POST',url))
def answer(req):
    return httpx2.Response(200,json={'type':'model','id':runner.MODEL,'display_name':'fake','created_at':'2026-01-01T00:00:00Z'})
def refuse(*a,**kw):raise AssertionError('Network forbidden')
with tempfile.TemporaryDirectory() as td:
    root=Path(td)
    for folder,body in {'configs':{'authentication':{'type':'user_oauth','client_id':'fake'}},'credentials':{'access_token':'expired-fake','refresh_token':'refresh-fake','expires_at':1}}.items():
        (root/folder).mkdir();p=root/folder/'test.json';p.write_text(json.dumps(body));p.chmod(0o600)
    env=dict(os.environ)
    for key in ['ANTHROPIC_API_KEY','ANTHROPIC_AUTH_TOKEN','ANTHROPIC_BASE_URL']:env.pop(key,None)
    env.update(ANTHROPIC_CONFIG_DIR=td,ANTHROPIC_PROFILE='test')
    with patch.dict(os.environ,env,clear=True),patch.object(httpx2.Client,'post',fake_post),patch.object(socket,'getaddrinfo',refuse),patch.object(socket.socket,'connect',refuse):
        with runner.make_client(httpx2.MockTransport(answer)) as client:
            print('model=',client.models.retrieve(runner.MODEL).id)
            print('api_boundary_sent=',client._client._transport.sent)
            print('credential_posts_url_transport_is_boundary=',renewals)
