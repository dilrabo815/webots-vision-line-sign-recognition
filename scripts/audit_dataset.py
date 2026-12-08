"""Decode every original image and create exhaustive labeled contact sheets."""
from pathlib import Path
from collections import Counter
import json, hashlib
from PIL import Image, ImageDraw, ImageOps
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'controllers/vision_controller/sign_dataset'
OUT=ROOT/'results/dataset';OUT.mkdir(parents=True,exist_ok=True)
report={'sessions':{},'corrupt':[],'dimensions':{},'bytes':0,'images':0,'duplicate_groups':[]}
hashes={}
image_manifest=[]
near_pairs=[]
valid_total=0
class_totals={c:0 for c in ['stop','left','right','background']}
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
     image_manifest.append({'path':str(p.relative_to(DATA)), 'bytes':p.stat().st_size, 'sha256':hashlib.sha256(p.read_bytes()).hexdigest(), 'width':im.width, 'height':im.height, 'label':label, 'session':session.name})
   except Exception as e:report['corrupt'].append({'path':str(p.relative_to(DATA)),'error':str(e)})
  report['sessions'][session.name][label]=len(valid)
  valid_total+=len(valid);class_totals[label]+=len(valid)
  report['dimensions'][f'{session.name}/{label}']=dict(dims)
  for (pa,ia),(pb,ib) in zip(valid,valid[1:]):
   aa=np.asarray(ia.resize((32,32)),dtype=float);bb=np.asarray(ib.resize((32,32)),dtype=float)
   diff=float(np.abs(aa-bb).mean())
   if diff<1.0:near_pairs.append({'first':str(pa.relative_to(DATA)), 'second':str(pb.relative_to(DATA)), 'mean_abs_rgb_difference_32x32':diff})
  if valid:
   sheet=Image.new('RGB',(600,((len(valid)+4)//5)*112+30),'#e4e4e4');draw=ImageDraw.Draw(sheet);draw.text((8,8),f'{session.name} / {label} / all {len(valid)} images',fill='black')
   for i,(p,im) in enumerate(valid):
    x=(i%5)*120;y=(i//5)*112+30
    sheet.paste(ImageOps.contain(im,(112,84)),(x+4,y));draw.text((x+4,y+86),p.name,fill='black')
   sheet.save(OUT/f'{session.name}_{label}.jpg')
report['duplicate_groups']=[v for v in hashes.values() if len(v)>1]
report['valid_images']=valid_total
report['class_totals']=class_totals
report['empty_class_folders']=sum(n==0 for counts in report['sessions'].values() for n in counts.values())
report['near_duplicate_method']='Consecutive files within session/class, RGB resized to 32x32 with Pillow default resampling; mean absolute channel difference <1 on 0..255 scale. Screening candidates, not proof of stationary collection.'
report['near_duplicate_pairs']=near_pairs
(OUT/'manifest.json').write_text(json.dumps(image_manifest,indent=2)+'\n')
(OUT/'audit.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
