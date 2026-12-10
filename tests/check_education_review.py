"""Review-sheet transactions on authored data only; no access to runtime staging."""
from pathlib import Path
import copy, json, sys, uuid, hashlib
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from education_store import Education,dump,digest,now
root=Path(__file__).resolve().parent/'artifacts'/('education-review-'+uuid.uuid4().hex)
workspace=root/'workspace'; data=root/'data';workspace.mkdir(parents=True);data.mkdir()
edu=Education(data,workspace)
metadata={'name':'AUTHORED TECHNICAL FIXTURE','format':'englishflow-ielts','commercialAllowed':True,'rightsStatus':'VERIFIED_OPEN','license':'CC BY 4.0','source_ref':'authored-fixture','fixture':True}
payload={'target':'englishflow','language':'en','type':'choice','exam':{'id':'fixture-exam','skill':'Reading'},'section':{'id':'fixture-section'},'passage':'The fixture square is blue.','media':[],'question':{'id':'fixture-q1','type':'choice','prompt':'What color is the square?','options':['blue','red'],'acceptedAnswers':['blue'],'explanation':'The authored passage states blue.'},'fixture':True}
source={'tests':[{'id':'fixture-exam','sections':[{'questions':[{'id':'fixture-q1'},{'id':'fixture-q2'}]}]}]}
with edu._db() as db:
 db.execute('INSERT INTO edu_sources VALUES(?,?,?)',('fixture-source','authored',now()))
 db.execute('INSERT INTO edu_versions VALUES(?,?,?,?,?,?)',('fixture-version','fixture-source','hash',dump(metadata),dump(source),now()))
 for index in range(2):
  p=copy.deepcopy(payload);p['question']['id']=f'fixture-q{index+1}';p['order']=index
  db.execute('INSERT INTO edu_items VALUES(?,?,?,?,?,?,?,?,?)',(f'fixture-item{index+1}','fixture-source','fixture-version',p['question']['id'],digest(p),dump(p),'NEEDS_REVIEW','[]',now()))
sheet=edu.review_sheet(['fixture-item1','fixture-item2']);assert all(row['decision'] is None and not row['answer_verified'] for row in sheet['items'])
for row in sheet['items']:row.update(decision='APPROVED',reviewer='TEST FIXTURE ONLY',note='Technical transaction test, not specialist approval.',answer_verified=True,rights_verified=True)
before=hashlib.sha256(edu.db_path.read_bytes()).hexdigest();preview=edu.review_sheet_import({'sheet':sheet});assert not preview['blocked'] and not preview['applied'];assert before==hashlib.sha256(edu.db_path.read_bytes()).hexdigest()
result=edu.review_sheet_import({'sheet':sheet,'dry_run':False,'expected_preview_hash':preview['preview_hash']});assert result['reviewed']==2 and all(edu.item(row['item_id'])['status']=='APPROVED' for row in sheet['items'])
context=edu.review_context('fixture-item1',{});assert context['next_id']=='fixture-item2' and context['reviews']
original=edu.item('fixture-item1'); revised=edu.edit(original['id'],{'expected_hash':original['hash'],'question':{**original['payload']['question'],'explanation':'Authored technical revision; specialist review still required.'}});assert revised['status']=='NEEDS_REVIEW';assert edu.item(original['id'])['payload']==original['payload'];assert edu.review_sheet_import({'sheet':sheet})['blocked']
for stale in (
    lambda: edu.review(original['id'], {**sheet['items'][0]}),
    lambda: edu.edit(original['id'], {'expected_hash': original['hash'], 'question': {**payload['question'], 'explanation': 'Stale fixture edit'}}),
):
    try:
        stale()
        raise AssertionError('Superseded revision accepted a write')
    except ValueError as error:
        assert str(error) == 'SOURCE_OR_ITEM_SUPERSEDED'
restored=edu.edit(revised['id'],{'expected_hash':revised['hash'],'question':original['payload']['question']})
assert len({original['id'],revised['id'],restored['id']})==3 and restored['status']=='NEEDS_REVIEW'
decision={'expected_hash':restored['hash'],'reviewer':'TECHNICAL FIXTURE','note':'Repeat decision with the same authored synthetic input.','answer_verified':True,'rights_verified':True}
for value in ('APPROVED','REJECTED','APPROVED','APPROVED'):
    assert edu.review(restored['id'],{**decision,'decision':value})['status']==value
assert edu.validate(restored['id'])['status']=='APPROVED'
assert [r['decision'] for r in edu.review_context(restored['id'],{})['reviews']]==['APPROVED','REJECTED','APPROVED']
request={'item_ids':[restored['id'],'fixture-item2'],'target':'englishflow'}
export_preview=edu.export(request)
assert export_preview['dry_run'] and export_preview['preview']['manifest']['technicalFixture']
export=edu.export({**request,'dry_run':False,'expected_preview_hash':export_preview['hash']})
assert edu.exported(export['id'])==export_preview['preview']
history=Education(data,workspace).exports(1,0)
assert history['total']==1 and history['items'][0]['id']==export['id']
assert set(history['items'][0])=={'id','target','hash','created_at'}
assert edu.exports(1,1)['items']==[]
edu.review(restored['id'],{**decision,'decision':'REJECTED'})
assert edu.exports()['items'][0]['id']==export['id'], 'Historical metadata remains after review revocation'
try:
    edu.exported(export['id'])
    raise AssertionError('Pack download was allowed after approval changed')
except ValueError as error:
    assert str(error)=='EXPORT_REVIEW_OR_SOURCE_VERSION_CHANGED'
assert Path(export['path']).is_file()
# Mixed invalid decisions never partially apply, and NC source cannot be approved via a sheet.
with edu._db() as db:
 blocked={**metadata,'commercialAllowed':False,'license':'CC BY-NC-SA 4.0'}
 db.execute('INSERT INTO edu_sources VALUES(?,?,?)',('blocked-source','authored-nc',now()))
 db.execute('INSERT INTO edu_versions VALUES(?,?,?,?,?,?)',('blocked-version','blocked-source','hash',dump(blocked),'{}',now()))
 db.execute('INSERT INTO edu_items VALUES(?,?,?,?,?,?,?,?,?)',('blocked-item','blocked-source','blocked-version','fixture-nc',digest(payload),dump(payload),'BLOCKED_RIGHTS','[]',now()))
nc=edu.review_sheet(['blocked-item']);nc['items'][0].update(decision='APPROVED',reviewer='TEST ONLY',note='Do not bypass noncommercial rights boundary.',answer_verified=True,rights_verified=True)
preview=edu.review_sheet_import({'sheet':nc});assert preview['blocked']
try:edu.review_sheet_import({'sheet':nc,'dry_run':False,'expected_preview_hash':preview['preview_hash']});raise AssertionError('Rights bypass')
except ValueError:pass
assert edu.item('blocked-item')['status']=='BLOCKED_RIGHTS'
print('PASS authored review sheet preview/hash/version/atomic/rights/navigation:',root)
# Strict apply intent and sheet reference immutability.
for dry in [0,1,'false',None]:
 try:edu.review_sheet_import({'sheet':sheet,'dry_run':dry});raise AssertionError('Nonboolean dry_run accepted')
 except ValueError:pass
modified=copy.deepcopy(sheet);modified['items'][0]['rights']['commercialAllowed']=False
try:edu.review_sheet_import({'sheet':modified});raise AssertionError('Sheet reference modified')
except ValueError:pass
# A superseding revision inserted during planning must be rejected under the apply transaction.
fresh=edu.review_sheet(['fixture-item2']);fresh['items'][0].update(decision='REJECTED',reviewer='TEST FIXTURE',note='Explicit test of concurrent revision detection.')
preview=edu.review_sheet_import({'sheet':fresh});original_errors=edu._errors
# Rejected rows skip validation; inject revision at the next source lookup during planning.
original_source=edu.source;injected=[False]
def concurrent_source(identity):
 value=original_source(identity)
 if not injected[0]:
  injected[0]=True
  with edu._db() as db:db.execute('INSERT INTO edu_item_links VALUES(?,?,?)',('fixture-item2','fixture-item1',now()))
 return value
edu.source=concurrent_source
try:edu.review_sheet_import({'sheet':fresh,'dry_run':False,'expected_preview_hash':preview['preview_hash']});raise AssertionError('Concurrent superseded sheet applied')
except ValueError:pass
assert edu.item('fixture-item2')['status']=='APPROVED'
edu.source=original_source
# Fixed local media mapping and magic checks; no remote fetch or arbitrary path.
media=workspace/'EnglishFlow'/'public'/'media';media.mkdir(parents=True)
(media/'fixture.wav').write_bytes(b'RIFF'+(36).to_bytes(4,'little')+b'WAVE'+b'fmt '+b'\0'*24)
with edu._db() as db:
 item=edu.item('fixture-item1');item['payload']['media']=[{'src':'/media/fixture.wav'}]
 db.execute('UPDATE edu_items SET payload=? WHERE id=?',(dump(item['payload']),item['id']))
raw,mime=edu.preview_media('fixture-item1');assert raw[:4]==b'RIFF' and mime=='audio/wav'
(media/'fixture.wav').write_bytes(b'not an audio file')
try:edu.preview_media('fixture-item1');raise AssertionError('Bad media signature accepted')
except ValueError:pass
print('PASS review strict intent/reference/concurrent supersede and fixed media magic checks')
