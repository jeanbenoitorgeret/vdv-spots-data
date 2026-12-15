# v2 allégée : les carreaux ne gardent que ce qu'il faut pour la carte ; le reste (fiche) va dans f/{même carreau}.json
import json, glob, os, sys
V=sys.argv[1]
n=0
for f in glob.glob(V+'/t/*/*.json'):
  rows=json.load(open(f)); key=f[len(V)+3:-5]
  t=[]; det={}
  for r in rows:
    r=list(r)+['']*(19-len(r))
    t.append([r[0],r[1],r[2],r[3],r[4],r[5],r[6],r[16],r[17]])
    d=[r[7],r[8],r[9],r[10],r[11],r[12],r[13],r[14],r[15],r[18]]
    while d and d[-1]=='': d.pop()
    if d: det[r[0]]=d
  json.dump(t,open(f,'w',encoding='utf-8'),ensure_ascii=False,separators=(',',':'))
  os.makedirs(os.path.dirname(V+'/f/'+key),exist_ok=True)
  json.dump(det,open(V+'/f/'+key+'.json','w',encoding='utf-8'),ensure_ascii=False,separators=(',',':'))
  n+=1
m=json.load(open(V+'/meta.json'))
m['fields']=['id','name','cat','type','lat','lon','commune','rank','src']
m['detailFields']=['addr','web','phone','opening_hours','wikidata','wikipedia','image','labels','desc','photo_credit']
m['detailFiles']='f/{z}/{x}_{y}.json : { id: [champs de detailFields] } (chargé à l’ouverture d’une fiche)'
json.dump(m,open(V+'/meta.json','w'),ensure_ascii=False,indent=1)
print('carreaux', n)
