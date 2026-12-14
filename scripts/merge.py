# Fusionne DATAtourisme + OpenStreetMap -> tuiles finales, index de recherche, vues d'ensemble.
# Licence de la base produite : ODbL 1.0 (dérivée d'OpenStreetMap) ; DATAtourisme sous Licence Ouverte Etalab 2.0.
import json, math, glob, os, re, sys, gzip, unicodedata, collections, time
from shapely.geometry import shape, Point
from shapely import STRtree
ROOT = os.path.join(os.path.dirname(__file__), '..')
WORK = os.path.join(ROOT, 'work'); OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'site', 'v1')
Z = 10
CATS = ['patri', 'nature', 'resto', 'prod', 'loisir', 'heberg', 'info']
STOP = set('le la les de du des et en au aux sur sous l d a the restaurant hotel camping chateau eglise cafe bar domaine chambre chambres hotes gite gites musee maison'.split())
def norm_words(s):
  s = unicodedata.normalize('NFD', (s or '').lower()); s = ''.join(c for c in s if unicodedata.category(c) != 'Mn')
  return [w for w in re.split(r'[^a-z0-9]+', s) if len(w) > 1]
def sig(s): return set(w for w in norm_words(s) if w not in STOP)
def same_name(a, b):
  A, B = sig(a), sig(b)
  if not A or not B: return 1.0 if norm_words(a) == norm_words(b) and norm_words(a) else 0.0
  return len(A & B) / min(len(A), len(B))
def hav(a, b, c, d):
  p = math.radians; x = math.sin(p(c-a)/2)**2 + math.cos(p(a))*math.cos(p(c))*math.sin(p(d-b)/2)**2
  return 2*6371000*math.asin(math.sqrt(x))
def tile(lat, lon, z=Z):
  n = 2**z; return int((lon+180)/360*n), int((1-math.asinh(math.tan(math.radians(lat)))/math.pi)/2*n)

t0 = time.time()
# --- communes (point dans polygone), pour ne jamais afficher une commune approximative
feats = json.load(gzip.open(os.path.join(ROOT, 'raw', 'communes.geojson.gz')))['features']
geoms = [shape(f['geometry']) for f in feats]; names = [f['properties']['nom'] for f in feats]
tree = STRtree(geoms)
def commune_of(lat, lon):
  pt = Point(lon, lat)
  for i in tree.query(pt, predicate='within' if False else 'intersects'):
    return names[int(i)]
  return ''
print('communes', len(geoms), round(time.time()-t0), 's', file=sys.stderr)

items = []  # dict par lieu
grid = collections.defaultdict(list)
cell = lambda la, lo: (round(la*200), round(lo*140))
def near(la, lo):
  a, b = cell(la, lo)
  for i in (-1, 0, 1):
    for j in (-1, 0, 1):
      yield from grid.get((a+i, b+j), ())
stats = collections.Counter()
for f in sorted(glob.glob(WORK + '/dt/*.json')):
  for uid, name, cat, typ, lat, lon, commune, addr, web, labels, desc in json.load(open(f)):
    dup = None
    for k in near(lat, lon):
      q = items[k]
      if q['cat'] == cat and hav(lat, lon, q['lat'], q['lon']) < 150 and same_name(name, q['name']) >= 0.8: dup = q; break
    if dup:
      stats['dt_dup'] += 1
      if not dup['desc'] and desc: dup['desc'] = desc
      continue
    it = dict(id='d' + uid, name=name, cat=cat, type=typ, lat=lat, lon=lon, commune=commune, addr=addr, web=web, phone='', oh='', wd='', wp='', img='', labels=labels, desc=desc, src='d')
    grid[cell(lat, lon)].append(len(items)); items.append(it)
print('dt', len(items), dict(stats), round(time.time()-t0), 's', file=sys.stderr)
for f in sorted(glob.glob(WORK + '/osm/*.json')):
  for oid, name, cat, typ, lat, lon, city, addr, web, phone, oh, wd, wp, img, desc in json.load(open(f)):
    twin = None; best = 0
    for k in near(lat, lon):
      q = items[k]; d = hav(lat, lon, q['lat'], q['lon'])
      if d > 250: continue
      s = same_name(name, q['name'])
      if s >= 0.6 and (q['cat'] == cat or (s >= 0.99 and d < 80)) and s > best: twin, best = q, s
    if twin:
      stats['merged' if twin['src'] != 'o' else 'osm_dup'] += 1
      for k2, v in (('phone', phone), ('oh', oh), ('wd', wd), ('wp', wp), ('img', img), ('web', web)):
        if v and not twin[k2]: twin[k2] = v
      if twin['src'] == 'd': twin['src'] = 'do'
      # le type OSM est souvent plus juste pour le patrimoine (ex. Château, Abbaye)
      if twin['cat'] == 'patri' and cat == 'patri' and twin['type'] in ('Site culturel', 'Patrimoine bâti', 'Monument', 'Patrimoine urbain'): twin['type'] = typ
      continue
    it = dict(id=oid, name=name, cat=cat, type=typ, lat=lat, lon=lon, commune=city, addr=addr, web=web, phone=phone, oh=oh, wd=wd, wp=wp, img=img, labels='', desc=desc, src='o')
    grid[cell(lat, lon)].append(len(items)); items.append(it)
print('fusion', len(items), dict(stats), round(time.time()-t0), 's', file=sys.stderr)

# --- commune exacte par polygone si absente ou issue d'OSM (addr:city parfois faux)
for it in items:
  if it['src'] == 'o' or not it['commune']:
    c = commune_of(it['lat'], it['lon'])
    it['commune'] = c
print('communes ok', round(time.time()-t0), 's', file=sys.stderr)

GENERIC = set('les des aux sur saint sainte st ste eglise chapelle chateau notre dame parc jardin jardins musee office tourisme place pont tour moulin source point vue grotte plage lac fontaine croix abbaye monument aux morts lavoir ancien ancienne vieux vieille grand grande petit petite rue'.split())
PHARE_T = {'Château', 'Abbaye', 'Musée', 'Site archéologique', 'Ensemble fortifié', 'Fort', 'Cascade', 'Grotte', 'Gorges', 'Sommet', 'Réserve naturelle', 'Parc à thème', 'Zoo', 'Aquarium', 'Office de tourisme', 'Plage', 'Point de vue'}
def rank(it):
  r = {'patri': 6, 'nature': 5, 'info': 6, 'loisir': 4, 'prod': 3, 'resto': 3, 'heberg': 1}[it['cat']]
  if it['wd'] or it['wp']: r += 3
  if it['type'] in PHARE_T: r += 1
  if it['labels'] and re.search(r'Monument Historique|Musée de France|Plus Beaux Villages|Grand Site|Patrimoine mondial|Jardin remarquable', it['labels']): r += 2
  return r

tiles = collections.defaultdict(list); search = collections.defaultdict(list)
ov = {z: collections.defaultdict(lambda: [0.0, 0.0, 0] + [0]*len(CATS)) for z in (6, 7, 8, 9)}
for it in items:
  rk = rank(it); x, y = tile(it['lat'], it['lon'])
  tiles[(x, y)].append([it['id'], it['name'], it['cat'], it['type'], it['lat'], it['lon'], it['commune'], it['addr'], it['web'], it['phone'], it['oh'], it['wd'], it['wp'], it['img'], it['labels'], it['desc'], rk, it['src']])
  for z in ov:
    a = ov[z][tile(it['lat'], it['lon'], z)]; a[0] += it['lat']; a[1] += it['lon']; a[2] += 1; a[3 + CATS.index(it['cat'])] += 1
  if rk >= 8 or it['cat'] == 'info':
    keys = set(w[:2] for w in norm_words(it['name']) if len(w) >= 3 and w not in GENERIC)
    for k in keys: search[k].append([it['name'], it['cat'], it['type'], round(it['lat'], 5), round(it['lon'], 5), it['commune'], rk])
os.makedirs(OUT + '/t', exist_ok=True); os.makedirs(OUT + '/s', exist_ok=True)
MAXN = 2500; split = []
def write_tile(z, x, y, rows):
  if len(rows) > MAXN and z < 13:
    split.append(f'{z}/{x}_{y}')
    kids = collections.defaultdict(list)
    for r in rows: kids[tile(r[4], r[5], z + 1)].append(r)
    for (cx, cy), kr in kids.items(): write_tile(z + 1, cx, cy, kr)
    return
  rows.sort(key=lambda r: -r[16])
  os.makedirs(f'{OUT}/t/{z}', exist_ok=True)
  json.dump(rows, open(f'{OUT}/t/{z}/{x}_{y}.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
for (x, y), rows in tiles.items():
  for r in rows:
    if len(r[15]) > 300: r[15] = r[15][:300].rsplit(' ', 1)[0].rstrip(',;:.') + '…'
  write_tile(Z, x, y, rows)
for k, rows in search.items():
  json.dump(rows, open(f'{OUT}/s/{k}.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
for z, d in ov.items():
  json.dump([[round(v[0]/v[2], 4), round(v[1]/v[2], 4)] + v[3:] for v in d.values()], open(f'{OUT}/overview_z{z}.json', 'w'), separators=(',', ':'))
by = collections.Counter(it['cat'] for it in items)
meta = {'version': 1, 'generated': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'tileZoom': Z, 'cats': CATS, 'count': len(items), 'byCat': by, 'merge': stats,
        'tiles': len(tiles), 'split': split, 'searchKeys': len(search), 'searchFields': ['name', 'cat', 'type', 'lat', 'lon', 'commune', 'rank'],
        'fields': ['id', 'name', 'cat', 'type', 'lat', 'lon', 'commune', 'addr', 'web', 'phone', 'opening_hours', 'wikidata', 'wikipedia', 'image', 'labels', 'desc', 'rank', 'src'],
        'licence': 'ODbL 1.0 (base dérivée © contributeurs OpenStreetMap) + DATAtourisme (Licence Ouverte Etalab 2.0)'}
json.dump(meta, open(f'{OUT}/meta.json', 'w'), ensure_ascii=False, indent=1)
print(json.dumps(meta, ensure_ascii=False)[:600])
print('total', round(time.time()-t0), 's', file=sys.stderr)
