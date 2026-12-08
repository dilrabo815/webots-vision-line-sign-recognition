"""Decode every original image and create exhaustive labeled contact sheets."""
from pathlib import Path
from collections import Counter
import json, hashlib
from PIL import Image, ImageDraw, ImageOps
ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'controllers/vision_controller/sign_dataset'
OUT=ROOT/'results/dataset';OUT.mkdir(parents=True,exist_ok=True)
report={'sessions':{},'corrupt':[],'dimensions':{},'bytes':0,'images':0,'duplicate_groups':[]}
hashes={}
for session in sorted(DATA.iterdir()):
 if not session.is_dir():continue
 report['sessions'][session.name]={}
 for label in ['stop','left','right','background']:
  files=sorted((session/label).glob('*.png'));report['sessions'][session.name][label]=len(files)
  dims=Counter();valid=[]
  for p in files:
   report['bytes']+=p.stat().st_size;report['images']+=1
   hashes.setdefault(hashlib.sha256(p.read_bytes()).hexdigest(),[]).append(str(p.relative_to(DATA)))
   try:
    with Image.open(p) as im:
     im.load();dims[str(im.size)]+=1;valid.append((p,im.convert('RGB').copy()))
   except Exception as e:report['corrupt'].append({'path':str(p.relative_to(DATA)),'error':str(e)})
  report['dimensions'][f'{session.name}/{label}']=dict(dims)
  if valid:
   sheet=Image.new('RGB',(600,((len(valid)+4)//5)*112+30),'#e4e4e4');draw=ImageDraw.Draw(sheet);draw.text((8,8),f'{session.name} / {label} / all {len(valid)} images',fill='black')
   for i,(p,im) in enumerate(valid):
    x=(i%5)*120;y=(i//5)*112+30
    sheet.paste(ImageOps.contain(im,(112,84)),(x+4,y));draw.text((x+4,y+86),p.name,fill='black')
   sheet.save(OUT/f'{session.name}_{label}.jpg')
report['duplicate_groups']=[v for v in hashes.values() if len(v)>1]
(OUT/'audit.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
