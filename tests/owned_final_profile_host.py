"""Bounded owned test PG/Knowledge host; request files affect only this Runner's handles."""
import json,sys,time
from pathlib import Path
from uuid import uuid4
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from runner import Runner
from core import Registry
import managed_profiles
workspace=Path(__file__).resolve().parents[2];base=Path(__file__).resolve().parent/'artifacts/final-build-orchestrator'/('shared-host-'+uuid4().hex)
registry=Registry(base/'data',workspace)
managed_profiles.configure_test(registry.data_root,workspace,workspace/'.tungos-test/postgres-2457798ec24b4267a1cf9a2960a86181',workspace/'.tungos-test/knowledge-grants-runtime-cd4166e5b9dd4c5c9b5ca6f84c974ee2',workspace/'.tungos-test/knowledge-f3-build-1daac8a897304e3f8f4130df4aff8858/bin/KnowledgeAssistant/debug')
runner=Runner(registry.data_root,[workspace]);root=workspace/'AI Knowledge Assistant';runs={}
try:
 for recipe in ('postgres.test','knowledge.test'):
    run=runner.service_start(root,recipe);runs[recipe]=run['id'];deadline=time.monotonic()+50
    while time.monotonic()<deadline:
        current=runner.get(run['id'])
        if current['service_status']=='healthy':break
        if current['status'] not in {'queued','running'}:raise RuntimeError('Owned test startup failed; inspect retained redacted Runner log')
        time.sleep(.2)
    assert runner.get(run['id'])['service_status']=='healthy'
 report={'status':'READY','base':str(base),'data_root':str(registry.data_root),'runs':runs,'source_urls':['http://127.0.0.1:15186'],'scope':'Owned synthetic PostgreSQL and retained F3 Knowledge; no external process adoption'}
 (base/'ready.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report),flush=True)
 deadline=time.monotonic()+3600
 while time.monotonic()<deadline and not (base/'request-stop').exists():
    if (base/'request-stop-knowledge').exists() and runner.get(runs['knowledge.test'])['status'] in {'queued','running'}:
        runner.service_stop(runs['knowledge.test']);print('OWNED_KNOWLEDGE_STOPPED_PG_RETAINED',flush=True)
    time.sleep(.2)
finally:runner.close();print('OWNED_TEST_HOST_STOPPED',flush=True)
