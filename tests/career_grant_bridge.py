"""Career source/core bridge; grant only on stdin, isolated retained Registry."""
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core import Registry,inspect_project
from integrations import Integrations
value=json.load(sys.stdin)
root=Path(__file__).resolve().parents[1]
artifact=Path(value['artifact']).resolve()
assert artifact.parent==root/'tests'/'artifacts' and artifact.name.startswith('career-grants-')
registry=Registry(artifact/'core',root.parent)
adapter=Integrations(registry)
if value['phase']=='connect':
    project=inspect_project(root.parent/'VietCareer AI',root.parent)
    registry.register([project])
    connection=adapter.connect({'project_id':project['id'],'base_url':value['base'],'token':value['token']})
    identity=connection['id']
    assert connection['application_type']=='career'
    assert adapter.metadata(identity)['state']=='CONNECTED'
    search=adapter.search(identity,'CAREERALPHA',10)
    assert search['state']=='CONNECTED' and search['data']['items']
    assert all(item['kind'] in ['job','profile','history'] for item in search['data']['items'])
    assert Integrations(registry).test(identity)['state']=='CONNECTED'
    assert value['token'] not in json.dumps(adapter.list())
    assert value['token'].encode() not in (artifact/'core'/'credentials'/(identity+'.bin')).read_bytes()
    backup=registry.backup()
    for file in Path(backup['path']).rglob('*'):
        assert file.name!='credentials'
        if file.is_file():assert value['token'].encode() not in file.read_bytes()
    print(json.dumps({'id':identity,'state':'CONNECTED','dpapi':True,'backup_secret_exclusion':True}))
else:
    assert adapter.test(value['id'])['state']=='REVOKED'
    assert adapter.metadata(value['id'])['state']=='REVOKED'
    assert adapter.search(value['id'],'CAREERALPHA')['state']=='REVOKED'
    print(json.dumps({'state':'REVOKED','blocked':True}))
