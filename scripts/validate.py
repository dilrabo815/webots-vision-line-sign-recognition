"""Static packaging validation; does not run simulation or change source files."""
from pathlib import Path
import ast,csv,hashlib,json,re
ROOT=Path(__file__).resolve().parents[1]
manifest=json.loads((ROOT/'docs/SOURCE_MANIFEST.json').read_text())
for entry in manifest:
 p=ROOT/entry['path'];assert hashlib.sha256(p.read_bytes()).hexdigest()==entry['sha256'],p
py=list(ROOT.rglob('*.py'))
for p in py:
 compile(p.read_bytes(),str(p),'exec')
imports=set()
for p in py:
 for n in ast.walk(ast.parse(p.read_text())):
  if isinstance(n,ast.Import): imports.update(a.name.split('.')[0] for a in n.names)
  elif isinstance(n,ast.ImportFrom) and n.module: imports.add(n.module.split('.')[0])
for p in (ROOT/'worlds').glob('*.wbt'):
 text=p.read_text();assert text.startswith('#VRML_SIM R2025a utf8')
 assert text.count('{')==text.count('}') and text.count('[')==text.count(']')
 controller=re.search(r'controller "([^"]+)"',text)[1]
 assert (ROOT/'controllers'/controller/(controller+'.py')).exists()
 for local in re.findall(r'"(textures/[^\"]+)"',text):assert (p.parent/local).is_file(),local
 for f in ['camera_width 320','camera_height 240','camera_fieldOfView 1.2','camera_rotation 0 1 0 0.35']:assert f in text
for p in ROOT.rglob('*.csv'):
 with p.open(newline='') as f:
  rows=list(csv.reader(f));assert rows and all(len(row)==len(rows[0]) for row in rows),p
for p in ROOT.rglob('*.json'):json.loads(p.read_text())
for p in ROOT.rglob('*.md'):
 for target in re.findall(r'\]\(([^)]+)\)',p.read_text()):
  if not re.match(r'https?://',target):assert (p.parent/target.split('#')[0]).exists(),(p,target)
files=[p for p in ROOT.rglob('*') if p.is_file() and '.git' not in p.parts]
assert max(p.stat().st_size for p in files)<100*1024*1024
for p in files:
 assert p.name not in ['.DS_Store','.env','hosts.yml','credentials']
 assert not any(s in p.parts for s in ['__pycache__','.venv','venv'])
 if p.suffix in ['.py','.md','.json','.txt']:
  s=p.read_text()
  assert not re.search(r'(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----)',s),p
print(json.dumps({'original_files_hash_verified':len(manifest),'python_files_compiled_in_memory':len(py),'imports':sorted(imports),'worlds':3,'csv_files':len(list(ROOT.rglob('*.csv'))),'total_files':len(files),'total_bytes':sum(p.stat().st_size for p in files),'largest_file_bytes':max(p.stat().st_size for p in files),'markdown_links':'all local targets exist','sensitive_patterns':'none found'},indent=2))
