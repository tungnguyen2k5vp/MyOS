"""Offline adapter transport/boundary checks; all writes use one retained isolated root."""
from pathlib import Path
import json
import socket
import sys
import threading
import time
from unittest.mock import patch
from uuid import uuid4
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core import Registry, inspect_project
from integrations import Integrations
root=Path(__file__).resolve().parents[1]
registry=Registry(root/'tests'/'artifacts'/('integrations-'+uuid4().hex),root.parent)
project=inspect_project(root.parent/'AI Knowledge Assistant',root.parent)
registry.register([project])
adapter=Integrations(registry)
class Response:
    def __init__(self,status,raw):self.status,self.raw=status,raw
    def read(self,_limit):return self.raw
class Connection:
    calls=[]
    response=Response(200,b'{}')
    error=None
    def __init__(self,*args,**kwargs):pass
    def request(self,*args,**kwargs):self.calls.append(args)
    def getresponse(self):
        if self.error:raise self.error
        return self.response
    def close(self):pass
with patch('integrations.http.client.HTTPConnection',Connection):
    for raw in [b'not json',b'[]',b'"text"',b'\xff']:
        Connection.response=Response(200,raw)
        assert adapter._http('http://127.0.0.1:15186','synthetic-test-only','grant')[0]=='MISCONFIGURED'
    Connection.response=Response(302,b'{}');before=len(Connection.calls)
    assert adapter._http('http://127.0.0.1:15186','synthetic-test-only','grant')[0]=='MISCONFIGURED'
    assert len(Connection.calls)==before+1,'Redirect must not cause a second request'
    Connection.error=socket.timeout()
    assert adapter._http('http://127.0.0.1:15186','synthetic-test-only','grant')[0]=='UNAVAILABLE'
    Connection.error=None
    for code,state in [('GRANT_REVOKED','REVOKED'),('GRANT_EXPIRED','EXPIRED'),('GRANT_CAPABILITY','GRANT_REQUIRED'),('GRANT_INVALID','AUTH_REQUIRED')]:
        Connection.response=Response(403,json.dumps({'code':code}).encode())
        assert adapter._http('http://127.0.0.1:15186','synthetic-test-only','grant')[0]==state
    Connection.response=Response(403,b'{"code":[]}')
    assert adapter._http('http://127.0.0.1:15186','synthetic-test-only','grant')[0]=='GRANT_REQUIRED'
    Connection.response=Response(200,b'X'*(2*1024*1024+1))
    assert adapter._http('http://127.0.0.1:15186','synthetic-test-only','grant')[0]=='MISCONFIGURED'
identity=str(uuid4())
adapter._save({'id':identity,'project_id':project['id'],'state':'CONNECTED','expires_at':'2099-01-01T00:00:00Z','granted_capabilities':['knowledge.document.metadata.read']})
credential=registry.data_root/'credentials'/(identity+'.bin')
credential.parent.mkdir(exist_ok=True)
credential.write_bytes(b'synthetic-unused')
with patch.object(adapter,'_http',side_effect=AssertionError('Missing capability must not contact source')):
    assert adapter.search(identity,'synthetic')['state']=='GRANT_REQUIRED'
for url in ['https://127.0.0.1:15186','http://localhost:15186','http://127.0.0.1:15186/evil','http://example.com:15186']:
    try:adapter._base(url)
    except ValueError:pass
    else:raise AssertionError('Unapproved URL accepted')
print('Adapter malformed/redirect/timeout/size/problemcode/capability/URL checks passed:',registry.data_root)

# Disconnect and an in-flight read share the same linearization lock.
adapter._save({'id':identity,'project_id':project['id'],'application_type':'knowledge','state':'CONNECTED',
    'expires_at':'2099-01-01T00:00:00Z','granted_capabilities':['knowledge.document.metadata.read'],
    'owner_id':'fixture-owner','grant_id':'fixture-grant','base_url':'http://127.0.0.1:15186'})
entered,release,disconnected=threading.Event(),threading.Event(),threading.Event()
def delayed(_base,_token,path,*args):
    if path=='grant':
        return 'CONNECTED',{'grant':{'id':'fixture-grant','ownerId':'fixture-owner','audience':'TungOS','expiresAt':'2099-01-01T00:00:00Z','capabilities':['knowledge.document.metadata.read']}},None
    entered.set()
    assert release.wait(3)
    return 'CONNECTED',{'ownerId':'fixture-owner','documents':[],'collections':[]},None
def disconnect():
    adapter.disconnect(identity)
    disconnected.set()
with patch('integrations.protect',return_value=b'fixture-bearer-unused'),patch.object(adapter,'_http',side_effect=delayed):
    reader=threading.Thread(target=lambda:adapter.metadata(identity))
    reader.start();assert entered.wait(2)
    closer=threading.Thread(target=disconnect);closer.start()
    assert not disconnected.wait(.1),'Disconnect raced ahead of an uncommitted read'
    release.set();reader.join(3);closer.join(3)
    assert not reader.is_alive() and not closer.is_alive() and disconnected.is_set()
    assert adapter._get(identity)['state']=='DISCONNECTED'
    assert adapter.metadata(identity)['state']=='DISCONNECTED'
    assert adapter._invalid(identity)['state']=='DISCONNECTED'
before=len(adapter.request_locks)
for index in range(20):
    try:adapter.request('missing-'+str(index),None,'grant')
    except KeyError:pass
    else:raise AssertionError('Unknown integration accepted')
assert len(adapter.request_locks)==before,'Invalid IDs allocated request locks'
print('Disconnect race/terminal-state/invalid-ID lock bounds passed')

# Superseded requests do not mark a healthy source offline or set backoff.
item=adapter._get(identity)
item.update(state='CONNECTED',granted_capabilities=['knowledge.search'])
adapter._save(item)
cancelled=threading.Event()
def superseded(_base,_token,path,*args):
    cancelled.set()
    return 'UNAVAILABLE',None,'cancelled synthetic read'
with patch('integrations.protect',return_value=b'fixture-bearer-unused'),patch.object(adapter,'_http',side_effect=superseded):
    assert adapter.search(identity,'old',cancelled=cancelled)['state']=='CANCELLED'
assert adapter._get(identity)['state']=='CONNECTED' and identity not in adapter.cooldown
def healthy(_base,_token,path,*args):
    grant={'id':'fixture-grant','ownerId':'fixture-owner','audience':'TungOS','expiresAt':'2099-01-01T00:00:00Z','capabilities':['knowledge.search']}
    return 'CONNECTED',{'grant':grant} if path=='grant' else {'items':[]},None
with patch('integrations.protect',return_value=b'fixture-bearer-unused'),patch.object(adapter,'_http',side_effect=healthy):
    assert adapter.search(identity,'new')['state']=='CONNECTED'
print('Cancelled request leaves source state/backoff healthy; immediate next query passed')
held,unlock=threading.Event(),threading.Event()
def hold_source_lock():
    with adapter.request_locks[identity]:
        held.set()
        assert unlock.wait(2)
locker=threading.Thread(target=hold_source_lock)
locker.start();assert held.wait(1)
try:
    started=time.monotonic()
    assert adapter.request(identity,None,'grant')['state']=='BUSY'
    assert time.monotonic()-started < .5
finally:
    unlock.set();locker.join(2)
assert adapter._get(identity)['state']=='CONNECTED' and identity not in adapter.cooldown
print('Contended source lock is bounded and does not poison connection state')
with patch.object(adapter,'_http',return_value=('CONNECTED',{'application':'knowledge','grantProtocolVersion':1,'database':{'ready':False}},None)):
    preflight=adapter.preflight({'project_id':project['id'],'base_url':'http://127.0.0.1:15186'})
    assert preflight['state']=='OFFLINE' and preflight['contract']['database']['ready'] is False
print('Database false readiness is OFFLINE, not READY')
with patch.object(adapter,'_http',return_value=('CONNECTED',{'application':'knowledge','grantProtocolVersion':1},None)):
    assert adapter.preflight({'project_id':project['id'],'base_url':'http://127.0.0.1:15186'})['state']=='UPGRADE_REQUIRED'

grant=healthy(None,None,'grant')[1]['grant']
for value, expected in [({**grant,'capabilities':None}, 'MISCONFIGURED'), ({**grant,'revokedAt':'2026-12-08T00:00:00Z'}, 'REVOKED')]:
    item.update(state='CONNECTED')
    adapter._save(item)
    adapter.cooldown.pop(identity,None)
    with patch('integrations.protect',return_value=b'fixture-bearer-unused'),patch.object(adapter,'_http',return_value=('CONNECTED',{'grant':value},None)):
        result=adapter.search(identity,'fixture',filters={'offset':0})
        assert result['state']==expected and result['data'] is None, result
print('Incomplete readiness and revoked/malformed grant stay fail-closed')
