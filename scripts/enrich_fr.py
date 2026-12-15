# Enrichissement FRANCE ENTIÈRE : site/v1 (DATAtourisme + OSM) -> site/v2
# + Ministère de la Culture (Mérimée, lieux culturels, Muséofile, jardins) + Wikidata + Overture (tri sévère)
# + fichier complet DATAtourisme (photos avec crédit, horaires). Agence Bio exclue (noms de particuliers).
import json, os, sys, math, re, glob, gzip, collections, time, pickle, urllib.parse, datetime
sys.path.insert(0, '/workspace/vdv-spots-map/sources')
import common, s_culture
import pyarrow.parquet as pq, pyarrow.compute as pc
from shapely.geometry import shape, Point
from shapely import STRtree
R='/workspace/vdv-spots-map'; SRC=R+'/site/v1'; OUT=sys.argv[1] if len(sys.argv)>1 else R+'/site/v2'; S=R+'/sources'
t0=time.time()
def log(*a): print(round(time.time()-t0),'s',*a,flush=True)
CATS=['patri','nature','resto','prod','loisir','heberg','info']
def tile(lat,lon,z=10):
  n=2**z; return int((lon+180)/360*n), int((1-math.asinh(math.tan(math.radians(lat)))/math.pi)/2*n)
# ---------- 1. base actuelle
rows=[]
for f in glob.glob(SRC+'/t/*/*.json'): rows+=json.load(open(f))
byid={r[0]:r for r in rows}
log('base v1', len(rows))
ischambre=lambda r: r[2]=='heberg' and 'hambre' in (r[3] or '')
def stats(L):
  c=collections.Counter(('chambre' if ischambre(r) else r[2]) for r in L)
  return dict(total=len(L), byCat=dict(c), photo_directe=sum(1 for r in L if r[13]), photo_possible=sum(1 for r in L if r[13] or r[11] or r[12]),
    desc=sum(1 for r in L if r[15]), horaires=sum(1 for r in L if r[10]))
BEFORE=stats(rows); log('avant', BEFORE)
grid=collections.defaultdict(list)
def gk(la,lo): return (round(la,2),round(lo,2))
def gadd(r): grid[gk(r[4],r[5])].append(r)
for r in rows: gadd(r)
byq=collections.defaultdict(list)
for r in rows:
  if r[11]: byq[r[11]].append(r)
def near(lat,lon):
  out=[]
  for dy in (-0.01,0,0.01):
    for dx in (-0.01,0,0.01): out+=grid.get((round(lat+dy,2),round(lon+dx,2)),())
  return out
def match(name,cat,typ,lat,lon,q=''):
  if q and q in byq: return byq[q][0]
  best=None
  for r in near(lat,lon):
    d=common.hav(lat,lon,r[4],r[5])
    if d<=150 and common.sim_name(name,r[1]): return r
    if d<40 and r[2]==cat and r[3]==typ: best=r
  return best
# ---------- communes (polygone) : France uniquement, commune exacte
feats=json.load(gzip.open(R+'/raw/communes.geojson.gz'))['features']
geoms=[shape(f['geometry']) for f in feats]; cnames=[f['properties']['nom'] for f in feats]; tree=STRtree(geoms)
def commune_of(lat,lon):
  pt=Point(lon,lat)
  for i in tree.query(pt,predicate='intersects'): return cnames[int(i)]
  return ''
log('communes', len(geoms))
PH={'Château','Abbaye','Musée','Site archéologique','Ensemble fortifié','Fort','Cascade','Grotte','Gorges','Sommet','Réserve naturelle','Parc à thème','Zoo','Aquarium','Office de tourisme','Plage','Point de vue'}
def rank(cat,typ,wd,wp,labels):
  r={'patri':6,'nature':5,'info':6,'loisir':4,'prod':3,'resto':3,'heberg':1}[cat]
  if wd or wp: r+=3
  if typ in PH: r+=1
  if labels and re.search(r'Monument Historique|Musée de France|Plus Beaux Villages|Grand Site|Patrimoine mondial|Jardin remarquable',labels): r+=2
  return r
def frphone(p):
  d=re.sub(r'\D','',p or '')
  if d.startswith('33') and len(d)==11: d='0'+d[2:]
  return ' '.join(d[i:i+2] for i in range(0,10,2)) if len(d)==10 and d.startswith('0') else ''
added=collections.Counter(); gains=collections.Counter(); samples=collections.defaultdict(list); newids=set()
seen_names=collections.defaultdict(list)
def addsrc(r,c):
  if c not in r[17]: r[17]=r[17]+c
def add(id_,name,cat,typ,lat,lon,web='',phone='',wd='',img='',labels='',desc='',src=''):
  name=re.sub(r'\s+',' ',(name or '')).strip()
  if len(name)<3: added['skip_noname_'+src]+=1; return None
  name=name[:1].upper()+name[1:]
  if re.fullmatch(r'canal du midi',name,re.I): return None
  nk=common.norm(name,False)
  if any(common.hav(lat,lon,a,b)<3000 for a,b in seen_names.get(nk,())): added['dup_new_'+src]+=1; return None
  m=match(name,cat,typ,lat,lon,wd)
  if m is not None: added['dup_'+src]+=1; return m
  com=commune_of(lat,lon)
  if not com: added['hors_france_'+src]+=1; return None
  seen_names[nk].append((lat,lon))
  r=[id_,name,cat,typ,round(lat,6),round(lon,6),com,'',web,phone,'',wd,'',img,labels,common.short(desc or '',300) if desc else '',rank(cat,typ,wd,'',labels),src]
  rows.append(r); gadd(r); byid[id_]=r; newids.add(id_)
  if wd: byq[wd].append(r)
  added[src]+=1; added[src+':'+('chambre' if ischambre(r) else cat)]+=1
  if len(samples[src])<15: samples[src].append(f'{name} ({typ}, {com})')
  return None
# ---------- 2. Ministère de la Culture
s_culture.in_zone=lambda la,lo: True
class StrictMap(dict):
  def get(self,k,d=None): return dict.get(self,k,('Monument','patri',0,'dénomination inconnue'))
s_culture.MAP=StrictMap(s_culture.MAP)
cult=[]
for nm,fn in (('merimee',s_culture.merimee),('lieuxculturels',lambda: s_culture.lieux_culturels(False)),('museofile',s_culture.museofile),('jardins',lambda: s_culture.baselieux('jardins.csv','nom_du_jardin','Jardin','nature'))):
  try:
    L=fn(); cult+=[(nm,x) for x in L]; log('culture',nm,len(L))
  except Exception as e: log('ERREUR culture',nm,e)
def de(c): return ("d'" if re.match(r'[AEIOUYÉÈÊÂÎÔH]',c or '',re.I) and not re.match(r'H[aâ]',c or '') else 'de ')+c
def clean_mh(name,com):
  n=name.strip()
  if com: n=re.sub(r'\s*\('+re.escape(com)+r'\)\s*$','',n)
  m=re.fullmatch(r"(.+?)\s*\((ancien|ancienne|anciens|anciennes)\)(.*)",n,re.I)
  if m: n=m.group(2).capitalize()+' '+m.group(1)[:1].lower()+m.group(1)[1:]+m.group(3)
  if com and not common.norm(n) : n=n+' '+de(com)
  return re.sub(r'\s+',' ',n).strip()
for nm,x in cult:
  if x['id'].startswith('MH:'): x['name']=clean_mh(x['name'],x.get('commune') or '')
  if not x.get('keep',True): added['culture_rejet']+=1; continue
  lab='Monument Historique' if x['id'].startswith('MH:') else ('Musée de France' if x['id'].startswith('MF:') else ('Jardin remarquable' if nm=='jardins' else ''))
  img=x.get('image') or ''
  img=img if img.startswith('File:') else ''
  m=add(x['id'],x['name'],x['cat'],x['type'],x['lat'],x['lon'],web=x.get('url','') or '',img=img,labels=lab,desc=x.get('desc',''),src='m')
  if m is not None:
    if x.get('desc') and not m[15]: m[15]=common.short(x['desc'],300); addsrc(m,'m'); gains['desc_culture']+=1
    if lab and lab not in (m[14] or ''): m[14]=((m[14]+' · ') if m[14] else '')+lab; addsrc(m,'m'); gains['label_'+lab]+=1
log('culture fini', dict(added))
# ---------- 3. Wikidata (France entière, via QLever)
src_txt=open(S+'/s_wikidata.py').read(); ns={}
exec(src_txt[src_txt.index('KEEP=['):src_txt.index('def parse')], ns); KEEP=ns['KEEP']; EXCL=ns['EXCL_WORDS']
def term(v):
  v=v.strip()
  if v.startswith('<'): return v[1:-1]
  if v.startswith('"'): return v[1:v.rfind('"')].replace('\\"','"')
  return v
wd={}
with open(S+'/fr/wd_fr.tsv',encoding='utf-8') as f:
  next(f)
  for line in f:
    p=line.rstrip('\n').split('\t')
    if len(p)<7: continue
    q=term(p[0]).rsplit('/',1)[1]
    if q in wd: continue
    wd[q]=[term(x) for x in p[1:7]]
log('wikidata items', len(wd))
GEN_DESC=re.compile(r"(situé|située|situés|situées|construit|construite)\s+(en|à|au|dans|sur)\b|^(église|chapelle|château|commune|écluse|pont|monument|lieu|site|ruine|grotte|tour|moulin|musée|bâtiment|édifice)\b[^.]{0,60}$",re.I)
wd_photo=0
for q,(label,coord,image,fr,desc,classes) in wd.items():
  m=re.match(r'Point\(([-\d.Ee+]+) ([-\d.Ee+]+)\)',coord,re.I)
  if not m: continue
  lo,la=float(m.group(1)),float(m.group(2))
  if not (41.3<=la<=51.2 and -5.3<=lo<=9.7): continue
  fname='File:'+urllib.parse.unquote(image.rsplit('/',1)[1]) if image else ''
  cls=[c for c in classes.split('|') if c]
  if not label or re.fullmatch(r'Q\d+',label): continue
  hit=None
  for lab,typ,cat in KEEP:
    if lab in cls: hit=(typ,cat); break
  excl=any(c in EXCL or c.startswith(('canton','commune','installation sportive','établissement','croix','unité urbaine','aire d','monument aux morts','cimetière','mairie','école','gare')) for c in cls)
  # photos pour nos lieux existants (même Qid, ou même nom à moins de 150 m)
  if fname:
    ex=byq.get(q,[None])[0] if q in byq else None
    if ex is None and hit and not excl:
      ex=match(label,hit[1].rstrip('?'),hit[0],la,lo)
    if ex is not None and not ex[13] and ex[0] not in newids:
      ex[13]=fname; addsrc(ex,'w'); gains['photo_wikidata_existants']+=1
  if not hit or excl: continue
  typ,cat=hit
  if cat=='heberg': continue
  if cat=='patri?':
    if not fr: continue
    cat='patri'
  if re.search(r'préfecture|Caisse d.épargne|gendarmerie|caserne|lycée|collège|hôpital|clinique|EHPAD|mairie|hôtel de ville',label,re.I) and typ!='Château': continue
  d=desc if desc and len(desc)>=40 and not GEN_DESC.search(desc) else ''
  wp=('fr:'+urllib.parse.unquote(fr.rsplit('/wiki/',1)[1]).replace('_',' ')) if fr else ''
  mm=add('WD:'+q,label,cat,typ,la,lo,wd=q,img=fname,desc=d,src='w')
  if mm is None and ('WD:'+q) in byid:
    r=byid['WD:'+q]
    if wp: r[12]=wp; r[16]=rank(r[2],r[3],r[11],r[12],r[14])
  elif mm is not None:
    if not mm[11]: mm[11]=q; addsrc(mm,'w'); gains['qid_existants']+=1
    if d and not mm[15]: mm[15]=d; addsrc(mm,'w'); gains['desc_wikidata']+=1
log('wikidata fini', dict(added), dict(gains))
# ---------- 4. Overture (tri sévère)
RESTO=re.compile(r'(restaurant|^bar$|pub|cafe|tea_room|bistro|brasserie|wine_bar|tapas|creperie|ice_cream|brunch|bar_and_grill|cocktail)')
PROD={'winery':'Domaine viticole','farm':'Ferme','brewery':'Brasserie artisanale','bakery':'Boulangerie','butcher_shop':'Boucherie','cheese_shop':'Fromagerie','chocolatier':'Chocolatier','patisserie':'Pâtisserie','pastry_shop':'Pâtisserie','wine_shop':'Cave à vin','liquor_store':'Cave','farmers_market':'Marché','honey_farm':'Miel','organic_grocery_store':'Bio','delicatessen':'Épicerie fine','specialty_food_store':'Épicerie fine','distillery':'Distillerie'}
PATRI={'historic_site':'Site historique','castle':'Château','monument':'Monument','museum':'Musée','art_gallery':'Galerie'}
HEB={'bed_and_breakfast':"Chambre d'hôtes",'hotel':'Hôtel','campground':'Camping','cottage':'Gîte / meublé','lodge':'Gîte / meublé','lodging':'Gîte / meublé','rv_park':'Aire camping-car'}
LOI={'amusement_park':'Parc de loisirs','theme_park':'Parc à thème','zoo':'Zoo','adventure_sports_center':'Activité','horseback_riding_service':'Équitation','equestrian_facility':'Équitation','golf_course':'Golf','water_park':'Parc aquatique','escape_room':'Escape game','boat_rental':'Location de bateaux','canoe_and_kayak_rental':'Canoë-kayak','bike_rental':'Location de vélos','winery_tour':'Visite'}
BAD=re.compile(r'(\bsarl\b|\bsas\b|\bsasu\b|\beurl\b|\bsci\b|\bsa\b|\bsnc\b|\bgaec\b|\bearl\b|restauration collective|traiteur|holding|\bcompany\b|siège|bureau|\bgroupe\b|\bcantine\b|self\b)',re.I)
CHAINS=re.compile(r"\b(mcdonald|burger king|kfc|subway|domino|o'tacos|pokawa|courtepaille|buffalo grill|hippopotamus|del arte|flunch|ibis|campanile|b&b hotels?|premi[eè]re classe|kyriad|f1\b|formule 1|carrefour|intermarch|leclerc|lidl|aldi|spar\b|casino|novotel|mercure|best western|kyriad|accor|holiday inn|courtyard|marriott|hilton|appart'?city|adagio|pizza hut|quick\b|starbucks|columbus|paul\b|brioche dor[ée]e|la mie c[aâ]line|marie blachère|ange\b|feuillette|nicolas\b|v and b|cavavin|biocoop|naturalia|la vie claire|picard|franprix|monoprix|auchan|super u|hyper u|u express|netto|leader price|grand frais|o'tacos|tacos|sushi shop|planet sushi|crêpe touch|la boucherie|léon de bruxelles|au bureau|o'sullivans|ninkasi|three brothers|big fernand|five guys|bagelstein|cojean|exki|class'croute|pomme de pain)",re.I)
WANTP=set(PROD)|set(PATRI)|set(HEB)|set(LOI)
pf=pq.ParquetFile(S+'/fr/overture_fr.parquet'); nov=0; kept_ov=0
for bi in range(pf.num_row_groups):
  t=pf.read_row_group(bi)
  conf=pc.fill_null(t['confidence'],0.0)
  t=t.filter(pc.greater_equal(conf,0.8))
  prim_a=pc.fill_null(pc.struct_field(t['taxonomy'],'primary'),'')
  keep_a=pc.or_(pc.is_in(prim_a,value_set=__import__('pyarrow').array(sorted(WANTP))),pc.match_substring_regex(prim_a,RESTO.pattern))
  t=t.filter(keep_a)
  for o in t.to_pylist():
    nov+=1
    if o.get('operating_status') in ('permanently_closed','temporarily_closed'): continue
    prim=((o.get('taxonomy') or {}).get('primary') or '')
    if not (prim in WANTP or (RESTO.search(prim) and 'fast_food' not in prim)): continue
    ds={s['dataset'] for s in (o['sources'] or [])}
    if not (ds & {'meta','Foursquare','AllThePlaces'}): continue
    adr=(o['addresses'] or [{}])[0] or {}
    if (adr.get('country') or 'FR')!='FR': continue
    name=((o['names'] or {}).get('primary') or '').strip()
    if len(name)<3 or BAD.search(name) or CHAINS.search(name) or name.isupper() and len(name)>25: continue
    lat=o['bbox']['ymin']; lon=o['bbox']['xmin']
    if prim in HEB: cat,typ='heberg',HEB[prim]
    elif prim in PROD: cat,typ='prod',PROD[prim]
    elif prim in PATRI: cat,typ='patri',PATRI[prim]
    elif prim in LOI: cat,typ='loisir',LOI[prim]
    else: cat,typ='resto',('Bar' if 'bar' in prim or prim=='pub' else 'Café' if 'cafe' in prim or 'tea' in prim else 'Restaurant')
    if cat=='heberg' and re.search(r'chambres? d.?h[oô]tes?|b&b|bed and breakfast',name,re.I): typ="Chambre d'hôtes"
    elif cat=='heberg' and re.search(r'g[iî]tes?',name,re.I): typ='Gîte / meublé'
    elif cat=='heberg' and re.search(r'camping',name,re.I): typ='Camping'
    web=(o['websites'] or [''])[0] or ''
    if re.search(r'facebook\.com|instagram\.com',web): web=''
    m=add('ov:'+o['id'][:12],name,cat,typ,lat,lon,web=web[:150],phone=frphone((o['phones'] or [''])[0] or ''),src='v')
    if m is None and ('ov:'+o['id'][:12]) in byid: kept_ov+=1
    elif m is not None:
      ph=frphone((o['phones'] or [''])[0] or '')
      if ph and not m[9]: m[9]=ph; addsrc(m,'v'); gains['tel_overture']+=1
  log('overture groupe',bi,'/',pf.num_row_groups,'lus',nov,'ajoutés',kept_ov)
log('overture fini', dict(added))
# ---------- 5. Fichier complet DATAtourisme : photos + crédit, horaires
E=pickle.load(open(S+'/fr/dt_edges.pkl','rb')); log('dt edges chargés',{k:len(v) for k,v in E.items()})
def first(d,k): v=d.get(k); return v[0] if v else ''
agent_name=lambda a: first(E['legalName'],a)
TODAY=datetime.date(2026,12,15)
DAYS={'Monday':'Mo','Tuesday':'Tu','Wednesday':'We','Thursday':'Th','Friday':'Fr','Saturday':'Sa','Sunday':'Su','PublicHolidays':'PH'}
ORDER=['Mo','Tu','We','Th','Fr','Sa','Su','PH']
def dparse(s):
  try: return datetime.date.fromisoformat(s[:10])
  except Exception: return None
def days_txt(ds):
  ds=sorted(set(ds),key=ORDER.index); out=[]; i=0
  while i<len(ds):
    j=i
    while j+1<len(ds) and ds[j+1]!='PH' and ORDER.index(ds[j+1])==ORDER.index(ds[j])+1: j+=1
    out.append(ds[i] if j==i else (ds[i]+('-' if j>i+1 else ',')+ds[j])); i=j+1
  return ','.join(out)
def hours_of(loc):
  per=collections.defaultdict(lambda: collections.defaultdict(list))
  for h in E['openingHoursSpecification'].get(loc,()):
    vf=dparse(first(E['validFrom'],h)); vt=dparse(first(E['validThrough'],h))
    if vt and vt<TODAY: continue
    if vf and vf>TODAY+datetime.timedelta(days=200): continue
    o=first(E['opens'],h)[:5]; c=first(E['closes'],h)[:5]
    days=[DAYS.get(d.rsplit('/',1)[-1].rsplit('#',1)[-1]) for d in E['dayOfWeek'].get(h,())]
    days=[d for d in days if d]
    key=(vf,vt)
    tm=(o+'-'+c) if o and c and o!=c else ''
    per[key][tm]+=days or ['*']
  if not per: return ''
  parts=[]
  for (vf,vt),tms in sorted(per.items(),key=lambda kv:(kv[0][0] or TODAY))[:2]:
    seg=[]
    bydays=collections.defaultdict(list)
    for tm,ds in tms.items():
      k=tuple(sorted(set(ds),key=lambda d: ORDER.index(d) if d in ORDER else -1)); bydays[k].append(tm)
    for ds,tl in bydays.items():
      tl=sorted(t for t in tl if t)
      dt=days_txt([d for d in ds if d!='*']) if '*' not in ds else ''
      seg.append((dt+' ' if dt else '')+(','.join(tl) if tl else ('ouvert' if dt else '')))
    seg=[s.strip() for s in seg if s.strip()]
    pre=''
    if vf and vt and (vt-vf).days<300: pre=f'{vf.day}/{vf.month}–{vt.day}/{vt.month} : '
    if seg or pre: parts.append(pre+('; '.join(seg) if seg else 'ouvert'))
  t=' | '.join(parts)
  return t if len(t)<=160 else t[:157].rsplit(' ',1)[0]+'…'
GOODHOST=re.compile(r'^https://')
UPG=re.compile(r'^http://([a-z0-9-]+\.)*(tourinsoft\.eu|apidae-tourisme\.com|datatourisme\.fr|sitlor\.fr|decibelles-data\.media\.tourinsoft\.eu)/')
def fixs(x):
  return (x or '').encode('utf-16','surrogatepass').decode('utf-16','ignore')
def credit_ok(c):
  c=fixs(c).strip()
  if len(c)<3 or re.fullmatch(r'[\d\W_]+',c): return ''
  if not re.search(r'[A-ZÀ-Ý©]',c): return ''
  if re.search(r'\.(jpe?g|png|webp)$',c,re.I): return ''
  if re.search(r'non communiqu|inconnu|^n/?a$|^aucun|^sans$|^libre de droit|^droits? r[ée]serv',c,re.I): return ''
  return c[:60]
poi_by_uid={}
for k in ('hasMainRepresentation','hasRepresentation','isLocatedAt','hasBeenCreatedBy','hasBeenPublishedBy'):
  for s in E[k]: poi_by_uid.setdefault(s.rsplit('/',1)[1][:12],s)
log('POI DT trouvés', len(poi_by_uid))
for r in rows:
  if not r[0].startswith('d'): continue
  s=poi_by_uid.get(r[0][1:])
  if not s: continue
  if not r[13]:
    reps=E['hasMainRepresentation'].get(s,[])+[x for x in E['hasRepresentation'].get(s,[]) if x not in E['hasMainRepresentation'].get(s,[])]
    for rep in reps:
      url=''
      for res in E['hasRelatedResource'].get(rep,()):
        u=first(E['locator'],res)
        if u.startswith('http://') and UPG.match(u): u='https://'+u[7:]
        if GOODHOST.match(u) and re.search(r'\.(jpe?g|png|webp)(\?|$)',u,re.I): url=u; break
      if not url: continue
      cr=''
      for an in E['hasAnnotation'].get(rep,()):
        cr=credit_ok(first(E['credits'],an))
        if cr: break
      if not cr: cr=agent_name(first(E['hasBeenCreatedBy'],s)) or agent_name(first(E['hasBeenPublishedBy'],s))
      cr=fixs(cr or 'Office de tourisme').strip()[:60]
      r[13]=fixs(url)
      while len(r)<19: r.append('')
      r[18]=cr; addsrc(r,'d'); gains['photo_datatourisme']+=1
      break
  if not r[10]:
    for loc in E['isLocatedAt'].get(s,()):
      h=hours_of(loc)
      if h: r[10]=fixs(h); gains['horaires_datatourisme']+=1; break
log('dt fini', dict(gains))
del E
AFTER=stats(rows); log('après', AFTER)
# ---------- 6. écriture : carreaux, recherche, vues d'ensemble
GENERIC=set('les des aux sur saint sainte st ste eglise chapelle chateau notre dame parc jardin jardins musee office tourisme place pont tour moulin source point vue grotte plage lac fontaine croix abbaye monument aux morts lavoir ancien ancienne vieux vieille grand grande petit petite rue'.split())
import unicodedata
def norm_words(s):
  s=unicodedata.normalize('NFD',(s or '').lower()); s=''.join(c for c in s if unicodedata.category(c)!='Mn')
  return [w for w in re.split(r'[^a-z0-9]+',s) if len(w)>1]
tiles=collections.defaultdict(list); search=collections.defaultdict(list)
ov={z: collections.defaultdict(lambda: [0.0,0.0,0]+[0]*len(CATS)) for z in (6,7,8,9)}
for r in rows:
  r[16]=rank(r[2],r[3],r[11],r[12],r[14])
  if r[15] and len(r[15])>300: r[15]=r[15][:300].rsplit(' ',1)[0].rstrip(',;:.')+'…'
  if len(r)>18 and not r[18]: del r[18:]
  tiles[tile(r[4],r[5])].append(r)
  for z in ov:
    a=ov[z][tile(r[4],r[5],z)]; a[0]+=r[4]; a[1]+=r[5]; a[2]+=1; a[3+CATS.index(r[2])]+=1
  rk=r[16]
  if rk>=8 or r[2]=='info' or (r[0] in newids and r[2] in ('patri','nature','loisir')) or ischambre(r):
    keys=set(w[:2] for w in norm_words(r[1]) if len(w)>=3 and w not in GENERIC)
    for k in keys: search[k].append([r[1],r[2],r[3],round(r[4],5),round(r[5],5),r[6],rk])
os.makedirs(OUT+'/t',exist_ok=True); os.makedirs(OUT+'/s',exist_ok=True)
MAXN=2500; split=[]
def write_tile(z,x,y,rs):
  if len(rs)>MAXN and z<13:
    split.append(f'{z}/{x}_{y}'); kids=collections.defaultdict(list)
    for r in rs: kids[tile(r[4],r[5],z+1)].append(r)
    for (cx,cy),kr in kids.items(): write_tile(z+1,cx,cy,kr)
    return
  rs.sort(key=lambda r:-r[16]); os.makedirs(f'{OUT}/t/{z}',exist_ok=True)
  json.dump(rs,open(f'{OUT}/t/{z}/{x}_{y}.json','w',encoding='utf-8'),ensure_ascii=False,separators=(',',':'))
for (x,y),rs in tiles.items(): write_tile(10,x,y,rs)
for k,rs in search.items(): json.dump(rs,open(f'{OUT}/s/{k}.json','w',encoding='utf-8'),ensure_ascii=False,separators=(',',':'))
for z,d in ov.items():
  json.dump([[round(v[0]/v[2],4),round(v[1]/v[2],4)]+v[3:] for v in d.values()],open(f'{OUT}/overview_z{z}.json','w'),separators=(',',':'))
by=collections.Counter(r[2] for r in rows)
meta={'version':2,'generated':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'tileZoom':10,'cats':CATS,'count':len(rows),'byCat':by,
  'tiles':len(tiles),'split':split,'searchKeys':len(search),'searchFields':['name','cat','type','lat','lon','commune','rank'],
  'fields':['id','name','cat','type','lat','lon','commune','addr','web','phone','opening_hours','wikidata','wikipedia','image','labels','desc','rank','src','photo_credit'],
  'src':{'d':'DATAtourisme (Licence Ouverte 2.0)','o':'© contributeurs OpenStreetMap (ODbL 1.0)','m':'Ministère de la Culture (Licence Ouverte 2.0)','w':'Wikidata (CC0) ; photos Wikimedia Commons (licence propre à chaque fichier)','v':'Overture Maps Foundation (CDLA-Permissive-2.0)'},
  'licence':'ODbL 1.0 (base dérivée © contributeurs OpenStreetMap) ; voir README pour chaque source'}
json.dump(meta,open(f'{OUT}/meta.json','w'),ensure_ascii=False,indent=1)
rep={'avant':BEFORE,'apres':AFTER,'ajouts':dict(added),'gains':dict(gains),'exemples':samples,'nouveaux':len(newids)}
json.dump(rep,open(R+'/sources/fr/report_fr.json','w'),ensure_ascii=False,indent=1)
log('FINI', json.dumps(rep,ensure_ascii=False)[:3000])
