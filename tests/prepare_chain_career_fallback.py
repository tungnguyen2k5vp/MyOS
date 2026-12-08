"""Fresh selected retained Career source snapshot; no database creation/build/install/cleanup."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
from uuid import uuid4

root = Path(__file__).resolve().parents[1]
chain = Path((root / "tests/artifacts/full-career-chain-path.txt").read_text().strip())
old = root / "tests/artifacts/deep-career-20261208"
manifest = json.loads((old / "manifest.json").read_text(encoding="utf-8"))
base = chain / ("career-fallback-" + uuid4().hex)
app = base / "application"
app.mkdir(parents=True)
hashes = {}
def copy(source, destination):
    assert not source.is_symlink() and not source.is_junction()
    if source.is_dir():
        destination.mkdir(exist_ok=True)
        for child in source.iterdir(): copy(child, destination / child.name)
    else:
        assert source.is_file() and source.stat().st_size < 8 * 1024 * 1024
        with destination.open("xb") as stream: stream.write(source.read_bytes())
        hashes[str(source)] = hashlib.sha256(source.read_bytes()).hexdigest()
for name in ("src", "package.json", "tsconfig.json", "next-env.d.ts", "next.config.mjs"):
    copy(Path(manifest["app"]) / name, app / name)
readiness = root.parent / "VietCareer AI/product/src/app/api/integrations/tungos/readiness/route.ts"
destination = app / "src/app/api/integrations/tungos/readiness/route.ts"
if not destination.exists():
    destination.parent.mkdir(parents=True)
    copy(readiness, destination)
for source in old.glob("*.mjs"): copy(source, base / source.name)
copy(old / "providers", base / "providers")
for link, target in ((app / "node_modules", root.parent / "VietCareer AI/product/node_modules"), (base / "node_modules", root.parent / "VietCareer AI/node_modules")):
    subprocess.run(["cmd.exe", "/d", "/c", "mklink", "/J", str(link), str(target)], check=True, capture_output=True)
manifest.update(app=str(app), port=15191, scope="Fresh selected retained source copy; same reserved synthetic R5 DB; Node no-delete guard, native ceiling retained")
(base / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
launcher = (root / "tests/career_next_runtime.mjs").read_text(encoding="utf-8")
launcher = launcher.replace("const workspace = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');", "const workspace = " + json.dumps(str(root.parent)) + ";")
launcher = launcher.replace("const base = path.join(workspace,'TungOS/tests/artifacts/deep-career-20261208');", "const base = " + json.dumps(str(base)) + ";").replace("15187", "15191")
(base / "runtime.mjs").write_text(launcher, encoding="utf-8")
(base / "source-hashes.json").write_text(json.dumps(hashes, indent=2), encoding="utf-8")
(chain / "career-fallback-path.txt").write_text(str(base), encoding="utf-8")
print("Prepared fresh Career fallback:", base)
