"""Persistent cancellation at safe action boundaries; retained isolated registry only."""
from pathlib import Path
import json
import sys
import threading
import time
from unittest.mock import patch
from uuid import uuid4
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core import Registry, discover
from operations import Operations

base=Path(__file__).parent/'artifacts/final-automation-storage'/('cancel-'+str(uuid4()))
project=base/'workspace/fixture';project.mkdir(parents=True);(project/'package.json').write_text('{}')
registry=Registry(base/'data',base/'workspace');registry.register(discover(base/'workspace'));identity=registry.projects()[0]['id']
operations=Operations(registry);other=Operations(registry)
templates=operations.workflow_templates();assert sum(item['status']=='READY' for item in templates)==8
assert sum(item['status']=='BLOCKED' for item in templates)==0
workflow=operations.workflow_from_template({'template_id':'daily-readiness','target_id':identity})
assert len(workflow['steps'])==3
for invalid in ({'template_id':'backup-metadata','target_id':identity},{'template_id':'unknown'},{'template_id':'project-health','target_id':'missing'}):
    try:operations.workflow_from_template(invalid)
    except (ValueError,KeyError):pass
    else:raise AssertionError('Unavailable template accepted')
entered=threading.Event();release=threading.Event();calls=[]
def action(action,target,deadline):
    calls.append(action);entered.set();release.wait(3)
    return {'status':'ready','retained_result':'Completed safe write boundary'}
operations._action=action
run=operations.workflow_run(workflow['id'],background=True)
assert entered.wait(3)
running_snapshot=operations._list('schedule_runs')
assert other.workflow_cancel(run['id'])['status']=='cancelling'
assert any(item['id']==run['id'] and item['status']=='cancelling' for item in other.workflow_runs())
release.set();deadline=time.monotonic()+5
while time.monotonic()<deadline:
    trace=next(item for item in operations.workflow_runs() if item['id']==run['id'])
    if trace['status'] not in {'running','cancelling'} and operations._object('schedule_runs',run['id'])['status']!='running':break
    time.sleep(.02)
assert trace['status']=='cancelled' and calls==['health'],trace
assert trace['steps'][0]['result']['retained_result']=='Completed safe write boundary'
# Reproduce a read delayed across the commit that releases the owner's lease.
with patch.object(operations,'_list',return_value=running_snapshot):
    assert next(item for item in operations.schedule_runs() if item['id']==run['id'])['status']=='cancelled'
assert other.workflow_cancel(run['id'])['status']=='cancelled'
assert len([item for item in operations.notifications()['items'] if item.get('run_id')==run['id']])==1
operations.close();other.close()
restarted=Operations(registry);assert next(item for item in restarted.workflow_runs() if item['id']==run['id'])['status']=='cancelled';restarted.close()
(base/'result.json').write_text(json.dumps({'status':'PASSED','trace':trace,'templates':templates},ensure_ascii=False,indent=2),encoding='utf-8')
print('PASS cross-instance cancellation, completed result retention, no next step, persistence/idempotence/notification dedup, registered templates; retained:',base)
