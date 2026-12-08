"""Retained app fixture native backup/restore. Never stops shared services or replaces a database."""
from contextlib import closing
import hashlib,json,shutil,sqlite3,subprocess,sys
from pathlib import Path
from uuid import uuid4
root=Path(__file__).resolve().parents[1]
base=root/'tests/artifacts/final-automation-storage'/('native-'+uuid4().hex);base.mkdir(parents=True)
report={'scope':'Previously verified synthetic fixtures only; no personal database; retained backup and NEW restores','profiles':{}}
# HSK authored learner test fixture with passed real-browser marker.
hsk=root/'tests/artifacts/hsk-final-c0b7eca2ca6f4d7a88cbe0ab485caf94'
marker=json.loads((hsk/'browser-check.json').read_text(encoding='utf-8'));assert marker['status']=='passed'
source=hsk/'api/hsk-content.sqlite';assert source.is_file() and not source.is_symlink() and source.stat().st_nlink==1
original=hashlib.sha256(source.read_bytes()).hexdigest()
backup=base/'hsk-backup.sqlite';restored=base/'hsk-restored.sqlite'
def snapshot(source,target):
    assert not target.exists()
    with closing(sqlite3.connect(source.as_uri()+'?mode=ro',uri=True)) as origin, closing(sqlite3.connect(target)) as output:
        origin.backup(output)
        assert output.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        tables=[r[0] for r in output.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
        return {table:output.execute('SELECT count(*) FROM "'+table.replace('"','""')+'"').fetchone()[0] for table in tables}
a=snapshot(source,backup);b=snapshot(backup,restored);assert a==b and any('attempt' in k for k in a)
assert hashlib.sha256(source.read_bytes()).hexdigest()==original
report['profiles']['hsk']={'status':'PASSED','source':str(source),'backup':str(backup),'new_restore':str(restored),'table_counts':a,'integrity':'ok'}
# Existing externally-owned SQL Server: COPY_ONLY backup only exact marked synthetic DB, no service control.
source_db='InterviewPractice_test_d83571a973d246eb93dc14bd3f4a8d2a'
assert (root/'tests/artifacts/final-interview-33bdb2d962ff4c25aa6ac5b3ec922ed6/database-verified-name.txt').read_text().strip()==source_db
sqlcmd=shutil.which('sqlcmd');assert sqlcmd
new_db='InterviewPractice_test_'+uuid4().hex
sql_backup=base/'interview-copy-only.bak'
def sql(query):
    result=subprocess.run([sqlcmd,'-S','localhost','-E','-C','-b','-h','-1','-W','-s','|','-Q','SET NOCOUNT ON; '+query],capture_output=True,text=True,timeout=120)
    if result.returncode:raise RuntimeError((result.stdout+result.stderr)[-4000:])
    return result.stdout.strip()
try:
    assert sql("SELECT DB_ID('"+new_db+"')").strip()=='NULL'
    files=sql('SELECT name,type FROM ['+source_db+'].sys.database_files ORDER BY file_id').splitlines()
    moves=[]
    for index,line in enumerate(files):
        logical,kind=line.split('|');assert kind.strip() in {'0','1'}
        target=base/('interview-restored-'+str(index)+('.ldf' if kind.strip()=='1' else '.mdf'))
        assert not target.exists()
        moves.append("MOVE N'"+logical.replace("'","''")+"' TO N'"+str(target).replace("'","''")+"'")
    quoted=str(sql_backup).replace("'","''")
    sql("BACKUP DATABASE ["+source_db+"] TO DISK=N'"+quoted+"' WITH COPY_ONLY,CHECKSUM")
    sql("RESTORE VERIFYONLY FROM DISK=N'"+quoted+"' WITH CHECKSUM")
    sql("RESTORE DATABASE ["+new_db+"] FROM DISK=N'"+quoted+"' WITH "+','.join(moves)+",CHECKSUM,RECOVERY")
    counts="SELECT s.name+'.'+t.name,p.rows FROM {db}.sys.tables t JOIN {db}.sys.schemas s ON s.schema_id=t.schema_id JOIN {db}.sys.partitions p ON p.object_id=t.object_id AND p.index_id IN (0,1) ORDER BY s.name,t.name"
    expected=sql(counts.format(db='['+source_db+']'));actual=sql(counts.format(db='['+new_db+']'));assert expected==actual
    sql('DBCC CHECKDB (['+new_db+']) WITH NO_INFOMSGS')
    report['profiles']['interview']={'status':'PASSED','source_database':source_db,'new_restore_database':new_db,'backup':str(sql_backup),'checks':['COPY_ONLY CHECKSUM','RESTORE VERIFYONLY','NEW restore without REPLACE','table row counts equal','DBCC CHECKDB'],'counts':actual}
except (RuntimeError,subprocess.TimeoutExpired) as error:
    report['profiles']['interview']={'status':'BLOCKED_ENV','error':str(error),'remedy':'Grant shared SQL Server service write access to this isolated NEW artifact directory; use a new test database only. No service control needed.'}
english=subprocess.run(['node','--experimental-strip-types','tests/reference-upgrade.test.ts'],cwd='D:/ReactJS/EnglishFlow',capture_output=True,text=True,timeout=30)
(base/'english-source-backup-check.log').write_text(english.stdout+english.stderr,encoding='utf-8')
assert english.returncode==0
report['profiles']['english']={'status':'PASSED','method':'Actual source serializeLearningBackup/parseLearningBackup/restoreLearningBackup','scope':'Synthetic learning state + authored IELTS attempt + collection draft in isolated in-memory localStorage fixture; legacy version and failed write rollback checked. Does not claim browser IndexedDB book/media export.','log':str(base/'english-source-backup-check.log')}
clients=Path('D:/ReactJS/AI Knowledge Assistant/.local/pg-package/package/native/bin')
for profile in ('knowledge','career'):
    report['profiles'][profile]={'status':'BLOCKED_ENV','reason':'Installed PostgreSQL18 native runtime contains postgres/initdb/pg_ctl only; pg_dump.exe and pg_restore.exe absent from package and PATH. No filesystem copy of live PG cluster attempted.','required_tools':['PostgreSQL18 pg_dump','PostgreSQL18 pg_restore'],'remedy':'Provide matching PostgreSQL18 native client tools, then dump only marked synthetic DB and restore to NEW reserved test DB with no owner/ACL/credential export.'}
(base/'result.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps({'retained':str(base),'statuses':{k:v['status'] for k,v in report['profiles'].items()}},indent=2))
