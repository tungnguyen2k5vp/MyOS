"""Bounded create-only productivity transfer. Preview/export never write storage."""
from datetime import datetime
import hashlib
import json
import uuid

from core import now, redact, validate_productivity

FIELDS = {'kind', 'title', 'content', 'url', 'project_id', 'tags', 'favorite', 'done'}
RECORD_FIELDS = FIELDS | {'id', 'version', 'created_at', 'updated_at', 'content_hash'}
TODO_FIELDS = {'priority', 'due_date', 'status'}


def record_fields(item):
    return {key: item[key] for key in FIELDS | (TODO_FIELDS if TODO_FIELDS <= set(item) else set())}


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)


def content_hash(value):
    return hashlib.sha256(canonical(value).encode('utf-8')).hexdigest()


class ProductivityTransfer:
    def __init__(self, registry):
        self.registry = registry

    def export(self, kind=None, query='', project_id=None):
        records = self.registry.productivity(kind, query, project_id)
        items = [{**item, 'content_hash': content_hash(record_fields(item))} for item in records[:50]]
        with self.registry.db() as db:
            db.execute('BEGIN')
            bounded_window = db.execute('SELECT count(*) FROM productivity').fetchone()[0] > 500
            value = {'format': 'tungos-productivity', 'schemaVersion': 1, 'exported_at': now(), 'limited': len(records) > 50 or bounded_window, 'items': items}
            self._decode(value)
            self._normalize(value, db)
        return value

    def markdown(self, kind=None, query='', project_id=None):
        pack = self.export(kind, query, project_id)
        if any(item['kind'] not in {'note', 'project_note', 'prompt'} for item in pack['items']):
            raise ValueError('Markdown export supports notes and prompts only; choose a supported kind or use JSON.')
        return '\n\n'.join('# ' + item['title'].replace('\n', ' ') + '\n\n' + item['content'] for item in pack['items'])

    def _decode(self, value):
        try:
            if isinstance(value, bytes):
                if len(value) > 61440:
                    raise ValueError('Productivity pack exceeds 60 KiB.')
                value = value.decode('utf-8-sig')
            if isinstance(value, str):
                if len(value.encode('utf-8')) > 61440:
                    raise ValueError('Productivity pack exceeds 60 KiB.')
                value = json.loads(value)
            if len(canonical(value).encode('utf-8')) > 61440:
                raise ValueError('Productivity pack exceeds 60 KiB.')
        except (TypeError, UnicodeError, json.JSONDecodeError) as error:
            raise ValueError('Productivity pack must be bounded UTF-8 JSON.') from error
        if not isinstance(value, dict) or set(value) != {'format', 'schemaVersion', 'exported_at', 'limited', 'items'} or value['format'] != 'tungos-productivity' or type(value['schemaVersion']) is not int or value['schemaVersion'] != 1 or type(value['limited']) is not bool or not isinstance(value['items'], list) or len(value['items']) > 50:
            raise ValueError('Unsupported productivity pack schema or item limit.')
        self._date(value['exported_at'])
        return value

    @staticmethod
    def _date(value):
        if not isinstance(value, str) or len(value) > 50:
            raise ValueError('Invalid productivity timestamp.')
        try:
            parsed = datetime.fromisoformat(value)
        except ValueError as error:
            raise ValueError('Invalid productivity timestamp.') from error
        if parsed.tzinfo is None:
            raise ValueError('Productivity timestamps require a timezone.')
        return parsed

    @staticmethod
    def _project(db, identity):
        row = db.execute('SELECT id FROM projects WHERE id=?', (identity,)).fetchone()
        if not row:
            raise ValueError('Productivity project reference does not exist locally; map the project before importing.')
        return row

    def _normalize(self, pack, db):
        records, ids = [], set()
        for item in pack['items']:
            if not isinstance(item, dict) or set(item) not in (RECORD_FIELDS, RECORD_FIELDS | TODO_FIELDS):
                raise ValueError('Every item requires the complete supported record fields; credentials/unknown fields are not accepted.')
            try:
                identity = str(uuid.UUID(item['id']))
            except (ValueError, TypeError, AttributeError) as error:
                raise ValueError('Imported item id must be a canonical UUID.') from error
            if identity != item['id'] or identity in ids or type(item['version']) is not int or not 1 <= item['version'] <= 2147483647:
                raise ValueError('Duplicate/noncanonical item id or invalid source version.')
            ids.add(identity)
            if self._date(item['updated_at']) < self._date(item['created_at']):
                raise ValueError('Updated timestamp precedes creation.')
            if item['project_id'] is not None and (not isinstance(item['project_id'], str) or not item['project_id']):
                raise ValueError('Project reference must be null or a local project id.')
            fields = validate_productivity(item, project_lookup=lambda identity: self._project(db, identity))
            if record_fields(item) != fields:
                raise ValueError('Pack fields must already have canonical normalized values.')
            # Existing save validation checks title/content; transfer also excludes credential-shaped tags/URLs.
            if any(redact(text) != text for text in [item['url'], *item['tags']]):
                raise ValueError('Credential-like data is not accepted in productivity packs.')
            checksum = content_hash(fields)
            if item['content_hash'] != checksum:
                raise ValueError('Productivity content hash mismatch.')
            records.append({**item, 'content_hash': checksum})
        return records

    def _preview(self, pack, db):
        records = self._normalize(pack, db)
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        has_links = 'productivity_import_links' in tables
        decisions = []
        for item in records:
            existing = db.execute('SELECT metadata FROM productivity WHERE id=?', (item['id'],)).fetchone()
            link = db.execute('SELECT content_hash,source_version,local_id,local_version FROM productivity_import_links WHERE external_id=?', (item['id'],)).fetchone() if has_links else None
            if existing:
                local = json.loads(existing[0])
                equal = local['version'] == item['version'] and content_hash(record_fields(local)) == item['content_hash']
                decisions.append({'external_id': item['id'], 'local_id': local['id'], 'action': 'SKIP' if equal else 'CONFLICT', 'reason': 'Matching immutable version/content.' if equal else 'Existing local record differs; no overwrite is permitted.'})
            elif link:
                row = db.execute('SELECT metadata FROM productivity WHERE id=?', (link[2],)).fetchone()
                local = json.loads(row[0]) if row else None
                equal = link[0] == item['content_hash'] and link[1] == item['version'] and local and local['version'] == link[3] and content_hash(record_fields(local)) == item['content_hash']
                decisions.append({'external_id': item['id'], 'local_id': link[2], 'action': 'SKIP' if equal else 'CONFLICT', 'reason': 'Previously imported same source version/content.' if equal else 'Imported source/local revision changed; preserve the local record.'})
            else:
                decisions.append({'external_id': item['id'], 'action': 'CREATE'})
        counts = {action: sum(item['action'] == action for item in decisions) for action in ('CREATE', 'SKIP', 'CONFLICT')}
        local_count = db.execute('SELECT count(*) FROM productivity').fetchone()[0]
        if local_count + counts['CREATE'] > 500:
            raise ValueError('Import would exceed the 500-record local transfer ceiling.')
        # Decisions cover hashes/version plus the complete normalized pack and relevant current state.
        preview_hash = content_hash({'pack': pack, 'decisions': decisions, 'local_count': local_count})
        return {'preview_hash': preview_hash, 'items': decisions, 'counts': counts, 'blocked': counts['CONFLICT'] > 0}, records

    def preview(self, value):
        pack = self._decode(value)
        with self.registry.db() as db:
            db.execute('BEGIN')
            return self._preview(pack, db)[0]

    def apply(self, value, expected_preview_hash):
        pack = self._decode(value)
        if not isinstance(expected_preview_hash, str) or len(expected_preview_hash) != 64:
            raise ValueError('A current preview_hash is required before import.')
        with self.registry.db() as db:
            db.execute('BEGIN IMMEDIATE')
            preview, records = self._preview(pack, db)
            if preview['preview_hash'] != expected_preview_hash:
                raise ValueError('Productivity preview changed; preview again before importing.')
            if preview['blocked']:
                raise ValueError('Productivity conflicts block the entire import; no records were written.')
            db.execute('CREATE TABLE IF NOT EXISTS productivity_import_links(external_id TEXT PRIMARY KEY,content_hash TEXT NOT NULL,source_version INTEGER NOT NULL,local_id TEXT NOT NULL,local_version INTEGER NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS productivity_transfer_receipts(id TEXT PRIMARY KEY,metadata TEXT NOT NULL)')
            receipt_id = content_hash(pack)
            prior = db.execute('SELECT metadata FROM productivity_transfer_receipts WHERE id=?', (receipt_id,)).fetchone()
            if prior:
                return {**json.loads(prior[0]), 'replayed': True}
            if db.execute('SELECT count(*) FROM productivity_transfer_receipts').fetchone()[0] >= 500:
                raise ValueError('Transfer receipt history reached its 500-import ceiling.')
            imported, stamp = [], now()
            for item, decision in zip(records, preview['items']):
                if decision['action'] != 'CREATE':
                    continue
                fields = validate_productivity(item, project_lookup=lambda identity: self._project(db, identity))
                local = {'id': str(uuid.uuid4()), **fields, 'version': 1, 'created_at': stamp, 'updated_at': stamp}
                raw = json.dumps(local, ensure_ascii=False)
                db.execute('INSERT INTO productivity VALUES(?,?)', (local['id'], raw))
                db.execute('INSERT INTO productivity_versions VALUES(?,?,?)', (local['id'], 1, raw))
                db.execute('INSERT INTO productivity_import_links VALUES(?,?,?,?,?)', (item['id'], item['content_hash'], item['version'], local['id'], 1))
                imported.append({'external_id': item['id'], 'source_version': item['version'], 'source_created_at': item['created_at'], 'source_updated_at': item['updated_at'], 'content_hash': item['content_hash'], 'local_id': local['id'], 'local_version': 1})
            receipt = {'id': receipt_id, 'created_at': stamp, 'pack_hash': receipt_id, 'counts': preview['counts'], 'imported': imported, 'replayed': False}
            db.execute('INSERT INTO productivity_transfer_receipts VALUES(?,?)', (receipt_id, json.dumps(receipt, ensure_ascii=False)))
            return receipt
