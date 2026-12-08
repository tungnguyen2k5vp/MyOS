"""Bounded local transforms. Inputs/results are never stored or sent to providers."""
import base64
import binascii
import colorsys
import csv
from datetime import datetime, timezone
import difflib
import hashlib
import io
import json
import platform
import re
import shutil
import subprocess
import sys
from urllib.parse import quote, unquote, urlsplit
from uuid import uuid4

TOOLS = ('json', 'csv', 'json-to-csv', 'csv-to-json', 'diff', 'base64-encode', 'base64-decode', 'url-encode', 'url-decode', 'url-parse', 'uuid', 'timestamp', 'checksum', 'color', 'regex', 'environment')


def transform(body):
    if set(body) - {'tool', 'text', 'other', 'pattern'} or body.get('tool') not in TOOLS:
        raise ValueError('Chọn công cụ local được hỗ trợ.')
    tool, text = body['tool'], body.get('text', '')
    if any(not isinstance(body.get(k, ''), str) or len(body.get(k, '')) > (300 if k == 'pattern' else 30000) for k in ('text', 'other', 'pattern')):
        raise ValueError('Nội dung tối đa 30000 ký tự; regex tối đa 300 ký tự.')
    try:
        if tool == 'json':
            value = json.dumps(json.loads(text), ensure_ascii=False, indent=2, allow_nan=False)
        elif tool in {'csv', 'csv-to-json'}:
            rows = list(csv.reader(io.StringIO(text, newline=''), strict=True))
            if len(rows) > 500 or any(len(row) > 100 for row in rows):
                raise ValueError('CSV tối đa 500 dòng và 100 cột.')
            if tool == 'csv-to-json':
                if not rows or len(set(rows[0])) != len(rows[0]) or any(len(row) != len(rows[0]) for row in rows[1:]):
                    raise ValueError('CSV cần header duy nhất và số cột đồng đều.')
                value = [dict(zip(rows[0], row)) for row in rows[1:]]
            else:
                value = rows
        elif tool == 'json-to-csv':
            rows = json.loads(text)
            if not isinstance(rows, list) or not 1 <= len(rows) <= 500 or any(not isinstance(row, dict) for row in rows):
                raise ValueError('Chuyển CSV cần mảng 1–500 object phẳng.')
            keys = list(rows[0])
            if len(keys) > 100 or any(set(row) != set(keys) or any(isinstance(v, (dict, list)) for v in row.values()) for row in rows):
                raise ValueError('Các object cần cùng bộ cột và giá trị đơn.')
            output = io.StringIO(newline='')
            writer = csv.DictWriter(output, fieldnames=keys)
            writer.writeheader()
            writer.writerows(rows)
            value = output.getvalue()
        elif tool == 'diff':
            value = ''.join(difflib.unified_diff(text.splitlines(True), body.get('other', '').splitlines(True), fromfile='trước', tofile='sau'))
        elif tool == 'base64-encode':
            value = base64.b64encode(text.encode()).decode('ascii')
        elif tool == 'base64-decode':
            value = base64.b64decode(text, validate=True).decode('utf-8')
        elif tool == 'url-encode':
            value = quote(text, safe='')
        elif tool == 'url-decode':
            value = unquote(text, errors='strict')
        elif tool == 'url-parse':
            parsed = urlsplit(text)
            if parsed.username or parsed.password:
                raise ValueError('Không hiển thị URL chứa credential.')
            value = {'scheme': parsed.scheme, 'host': parsed.hostname, 'port': parsed.port, 'path': parsed.path, 'query': parsed.query, 'fragment': parsed.fragment}
        elif tool == 'uuid':
            value = str(uuid4())
        elif tool == 'timestamp':
            value = datetime.fromtimestamp(float(text), timezone.utc) if re.fullmatch(r'-?\d+(\.\d+)?', text.strip()) else datetime.fromisoformat(text.replace('Z', '+00:00'))
            if value.tzinfo is None:
                raise ValueError('Ngày cần múi giờ, ví dụ +07:00 hoặc Z.')
            value = {'isoUtc': value.astimezone(timezone.utc).isoformat(), 'unixSeconds': value.timestamp()}
        elif tool == 'checksum':
            value = hashlib.sha256(text.encode()).hexdigest()
        elif tool == 'color':
            if not re.fullmatch(r'#[0-9a-fA-F]{6}', text):
                raise ValueError('Màu cần dạng #RRGGBB.')
            rgb = [int(text[i:i+2], 16) for i in (1, 3, 5)]
            hue, light, saturation = colorsys.rgb_to_hls(*(v/255 for v in rgb))
            value = {'hex': text.lower(), 'rgb': rgb, 'hsl': [round(hue*360, 2), round(saturation*100, 2), round(light*100, 2)]}
        elif tool == 'regex':
            if len(text) > 8000:
                raise ValueError('Regex giới hạn văn bản 8000 ký tự, 100 kết quả.')
            # ponytail: fixed stdlib child with wall timeout; no arbitrary code/flags or saved history.
            code = "import json,re,sys,itertools;v=json.load(sys.stdin);print(json.dumps([{'match':m.group(0),'start':m.start(),'end':m.end()} for m in itertools.islice(re.finditer(v['pattern'],v['text']),100)]))"
            try:
                run = subprocess.run([sys.executable, '-I', '-B', '-c', code], input=json.dumps({'pattern': body.get('pattern', ''), 'text': text}), capture_output=True, text=True, encoding='utf-8', timeout=.8, shell=False)
            except subprocess.TimeoutExpired:
                raise ValueError('Regex vượt 0,8 giây và tiến trình thử đã được dừng.') from None
            if run.returncode:
                raise ValueError('Biểu thức regex không hợp lệ.')
            value = json.loads(run.stdout)
        else:
            value = {'os': platform.platform(), 'python': platform.python_version(), 'tools': {name: shutil.which(name) for name in ('node', 'npm', 'dotnet', 'java', 'git', 'docker', 'uv', 'mvn')}, 'scope': 'Runtime paths only; environment values and secrets are not read.'}
    except (json.JSONDecodeError, UnicodeError, binascii.Error, csv.Error, OverflowError, OSError) as error:
        raise ValueError('Đầu vào không đúng định dạng hoặc nằm ngoài giới hạn công cụ.') from error
    if len(json.dumps(value, ensure_ascii=False).encode()) > 256000:
        raise ValueError('Kết quả vượt 256 KiB. Chia nhỏ nội dung.')
    return {'tool': tool, 'result': value, 'stored': False, 'scope': 'Local only; no provider or input history.'}
