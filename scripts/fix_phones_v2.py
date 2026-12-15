# Téléphones au format français (04 68 00 00 00) dans les fiches v2
import json, glob, re, sys
V=sys.argv[1]; n=0
def fr(p):
  d=re.sub(r'\D','',p or '')
  if d.startswith('0033'): d=d[2:]
  if d.startswith('33') and len(d)==11: d='0'+d[2:]
  return ' '.join(d[i:i+2] for i in range(0,10,2)) if len(d)==10 and d.startswith('0') else p
for f in glob.glob(V+'/f/*/*.json'):
  d=json.load(open(f)); ch=False
  for k,x in d.items():
    if len(x)>2 and x[2] and (x[2].startswith('+33') or x[2].startswith('0033') or re.fullmatch(r'0\d{9}',x[2].replace(' ','').replace('.',''))):
      y=fr(x[2].split(';')[0])
      if y!=x[2]: x[2]=y; ch=True; n+=1
  if ch: json.dump(d,open(f,'w',encoding='utf-8'),ensure_ascii=False,separators=(',',':'))
print('téléphones reformatés', n)
