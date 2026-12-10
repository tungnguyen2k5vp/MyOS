"""Authored review center browser fixture. Does not open/write main Education database."""
import json,os,sys,threading,subprocess,wave
from pathlib import Path
from http.server import ThreadingHTTPServer
from uuid import uuid4
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from server import Hub,Handler
from education_store import dump,digest,now
artifact=ROOT/'tests'/'artifacts'/('education-review-ui-'+uuid4().hex);workspace=artifact/'workspace';data=artifact/'data';workspace.mkdir(parents=True);data.mkdir();media=workspace/'EnglishFlow'/'public'/'media';media.mkdir(parents=True)
with wave.open(str(media/'fixture.wav'),'wb') as audio:audio.setnchannels(1);audio.setsampwidth(2);audio.setframerate(8000);audio.writeframes(b'\0\0'*800)
hub=Hub(workspace,data);edu=hub.education
metadata={'name':'AUTHORED TECHNICAL FIXTURE','format':'englishflow-ielts','commercialAllowed':True,'rightsStatus':'VERIFIED_OPEN','license':'CC BY 4.0','source_ref':'authored-fixture','fixture':True}
with edu._db() as db:
 db.execute('INSERT INTO edu_sources VALUES(?,?,?)',('fixture-source','authored',now()));db.execute('INSERT INTO edu_versions VALUES(?,?,?,?,?,?)',('fixture-version','fixture-source','hash',dump(metadata),'{}',now()))
 for index in range(2):
  payload={'target':'englishflow','language':'en','type':'choice','exam':{'id':'fixture-exam','title':'Authored technical exam','skill':'Reading'},'section':{'id':'fixture-section','title':'Authored section','audio':'/media/fixture.wav'},'passage':'The fixture square is blue.','media':[{'src':'/media/fixture.wav'}],'question':{'id':f'fixture-q{index+1}','type':'choice','prompt':f'Technical fixture {index+1}: what color is the square?','options':['blue','red'],'acceptedAnswers':['blue'],'explanation':'The authored passage states blue.'},'fixture':True}
  db.execute('INSERT INTO edu_items VALUES(?,?,?,?,?,?,?,?,?)',(f'fixture-item{index+1}','fixture-source','fixture-version',f'fixture-q{index+1}',digest(payload),dump(payload),'NEEDS_REVIEW','[]',now()))
 archived={'_tungos':{'fixture':True,'items':[{'id':'fixture-item1','hash':db.execute("SELECT hash FROM edu_items WHERE id='fixture-item1'").fetchone()[0],'version_id':'fixture-version'}]}}
 db.execute('INSERT INTO edu_exports VALUES(?,?,?,?,?)',(digest('authored-export-history'),'englishflow',digest(archived),dump(archived),now()))
server=ThreadingHTTPServer(('127.0.0.1',0),Handler);server.hub=hub;threading.Thread(target=server.serve_forever,daemon=True).start()
try:subprocess.run(['node',str(ROOT/'tests/check_education_review_ui.cjs')],cwd=ROOT,check=True,env={**os.environ,'EDU_REVIEW_URL':f'http://127.0.0.1:{server.server_port}','EDU_REVIEW_ARTIFACT':str(artifact)})
finally:server.shutdown();server.server_close();hub.close()
