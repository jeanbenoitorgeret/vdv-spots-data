# Extrait les lieux « à découvrir » d'OpenStreetMap (France entière) en tuiles z10, sans Overpass.
import osmium, json, math, os, sys, collections, re
SRC = os.path.join(os.path.dirname(__file__), '..', 'raw', 'france.osm.pbf')
OUT = os.path.join(os.path.dirname(__file__), '..', 'work', 'osm')
Z = 10
V = {
 'tourism': 'hotel guest_house camp_site caravan_site hostel chalet alpine_hut motel museum gallery viewpoint picnic_site theme_park zoo aquarium attraction information',
 'amenity': 'restaurant cafe bar pub fast_food ice_cream biergarten place_of_worship marketplace cinema theatre arts_centre library',
 'historic': 'castle ruins archaeological_site monument manor fort tower city_gate church abbey monastery chapel bridge aqueduct memorial windmill watermill',
 'man_made': 'windmill watermill',
 'natural': 'peak spring cave_entrance beach waterfall gorge cliff',
 'waterway': 'waterfall',
 'leisure': 'park garden nature_reserve sports_centre swimming_pool water_park golf_course horse_riding miniature_golf marina ice_rink',
 'shop': 'bakery pastry butcher cheese wine farm deli greengrocer chocolate confectionery alcohol organic art craft books gift antiques honey',
 'craft': 'winery brewery distillery cheese_maker beekeeper',
}
PAIRS = [(k, v) for k, vs in V.items() for v in vs.split()]
def cat(t):
  a, tr, hi, le, sh, na = t.get('amenity'), t.get('tourism'), t.get('historic'), t.get('leisure'), t.get('shop'), t.get('natural')
  M = lambda d, k: d.get(k)
  if tr in ('hotel','guest_house','camp_site','caravan_site','hostel','chalet','alpine_hut','motel'): return 'heberg', {'hotel':'Hôtel','guest_house':"Chambre d'hôtes",'camp_site':'Camping','caravan_site':'Aire camping-car','hostel':'Auberge','chalet':'Gîte','alpine_hut':'Refuge','motel':'Motel'}[tr]
  if a in ('restaurant','cafe','bar','pub','fast_food','ice_cream','biergarten'): return 'resto', {'restaurant':'Restaurant','cafe':'Café','bar':'Bar','pub':'Pub','fast_food':'Restauration rapide','ice_cream':'Glacier','biergarten':'Guinguette'}[a]
  if tr in ('museum','gallery'): return 'patri', 'Musée' if tr=='museum' else 'Galerie'
  H = {'castle':'Château','ruins':'Ruines','archaeological_site':'Site archéologique','monument':'Monument','manor':'Manoir','fort':'Fort','tower':'Tour','city_gate':'Porte','church':'Église','abbey':'Abbaye','monastery':'Monastère','chapel':'Chapelle','bridge':'Pont ancien','aqueduct':'Aqueduc','memorial':'Mémorial','windmill':'Moulin à vent','watermill':'Moulin'}
  if hi in H: return 'patri', H[hi]
  if a == 'place_of_worship': return 'patri', 'Chapelle' if t.get('building')=='chapel' else 'Église'
  if t.get('man_made') in ('windmill','watermill'): return 'patri', 'Moulin'
  if tr == 'viewpoint': return 'nature', 'Point de vue'
  if tr == 'picnic_site': return 'nature', 'Aire de pique-nique'
  N = {'peak':'Sommet','spring':'Source','cave_entrance':'Grotte','beach':'Plage','waterfall':'Cascade','gorge':'Gorges','cliff':'Falaise'}
  if na in N: return 'nature', N[na]
  if t.get('waterway') == 'waterfall': return 'nature', 'Cascade'
  if le in ('park','garden','nature_reserve'): return 'nature', {'park':'Parc','garden':'Jardin','nature_reserve':'Réserve naturelle'}[le]
  S = {'bakery':'Boulangerie','pastry':'Pâtisserie','butcher':'Boucherie','cheese':'Fromagerie','wine':'Cave à vin','farm':'Vente à la ferme','deli':'Épicerie fine','greengrocer':'Primeur','chocolate':'Chocolatier','confectionery':'Confiserie','alcohol':'Cave','organic':'Bio','art':'Art','craft':'Artisanat','books':'Librairie','gift':'Cadeaux','antiques':'Antiquités','honey':'Miel'}
  if sh in S: return 'prod', S[sh]
  C = {'winery':'Domaine viticole','brewery':'Brasserie artisanale','distillery':'Distillerie','cheese_maker':'Fromager','beekeeper':'Apiculteur'}
  if t.get('craft') in C: return 'prod', C[t.get('craft')]
  if a == 'marketplace': return 'prod', 'Marché'
  if tr in ('theme_park','zoo','aquarium'): return 'loisir', {'theme_park':'Parc de loisirs','zoo':'Zoo','aquarium':'Aquarium'}[tr]
  Lz = {'sports_centre':'Centre sportif','swimming_pool':'Piscine','water_park':'Parc aquatique','golf_course':'Golf','horse_riding':'Équitation','miniature_golf':'Mini-golf','marina':'Port de plaisance','ice_rink':'Patinoire'}
  if le in Lz: return 'loisir', Lz[le]
  if a in ('cinema','theatre','arts_centre','library'): return 'loisir', {'cinema':'Cinéma','theatre':'Théâtre','arts_centre':'Centre culturel','library':'Médiathèque'}[a]
  if tr == 'information' and t.get('information') == 'office': return 'info', 'Office de tourisme'
  if tr == 'attraction': return 'patri', 'Curiosité'
  return None
def tile(lat, lon, z=Z):
  n = 2**z
  return int((lon+180)/360*n), int((1-math.asinh(math.tan(math.radians(lat)))/math.pi)/2*n)
def row(kind, oid, t, lat, lon):
  c = cat(t)
  if not c: return None
  name = t.get('name') or ''
  if not name:
    if c[0] == 'nature' and c[1] in ('Point de vue','Cascade','Source','Grotte'): name = c[1]
    else: return None
  # piscines privées / terrains sans nom : ignorés ; lieux privés ignorés
  if t.get('access') in ('private','no'): return None
  if c[1] == 'Centre sportif' and not t.get('name'): return None
  if c[1] == 'Mémorial' and not (t.get('wikidata') or t.get('wikipedia')): return None
  if c[1] == 'Pont ancien' and not (t.get('wikidata') or t.get('wikipedia')): return None
  img = t.get('wikimedia_commons') if (t.get('wikimedia_commons') or '').startswith('File:') else (t.get('image') or '')
  return [kind+str(oid), name, c[0], c[1], round(lat,6), round(lon,6), t.get('addr:city',''),
          ' '.join(x for x in (t.get('addr:housenumber',''), t.get('addr:street','')) if x),
          t.get('website') or t.get('contact:website') or '', t.get('phone') or t.get('contact:phone') or '',
          t.get('opening_hours',''), t.get('wikidata',''), t.get('wikipedia',''), img, (t.get('description') or '')[:300]]

tiles = collections.defaultdict(list)
ways = {}  # way id -> (tags dict, node ref)
cnt = collections.Counter()
fp = osmium.FileProcessor(SRC, osmium.osm.NODE | osmium.osm.WAY).with_filter(osmium.filter.TagFilter(*PAIRS))
for o in fp:
  t = {tg.k: tg.v for tg in o.tags}
  if o.is_node():
    if not o.location.valid(): continue
    r = row('n', o.id, t, o.location.lat, o.location.lon)
    if r: x,y = tile(r[4], r[5]); tiles[(x,y)].append(r); cnt[r[2]] += 1
  elif o.is_way():
    refs = [n.ref for n in o.nodes]
    if not refs or not cat(t): continue
    ways[o.id] = (t, refs[len(refs)//2], refs[0])
print('pass1', dict(cnt), 'ways', len(ways), file=sys.stderr)
need = set()
for t, a, b in ways.values(): need.add(a); need.add(b)
loc = {}
for o in osmium.FileProcessor(SRC, osmium.osm.NODE).with_filter(osmium.filter.IdFilter(need)):
  if o.location.valid(): loc[o.id] = (o.location.lat, o.location.lon)
for wid, (t, a, b) in ways.items():
  if a in loc and b in loc:
    lat = (loc[a][0]+loc[b][0])/2; lon = (loc[a][1]+loc[b][1])/2
  elif a in loc: lat, lon = loc[a]
  else: continue
  r = row('w', wid, t, lat, lon)
  if r: x,y = tile(r[4], r[5]); tiles[(x,y)].append(r); cnt[r[2]] += 1
os.makedirs(OUT, exist_ok=True)
for (x,y), items in tiles.items():
  with open(os.path.join(OUT, f'{x}_{y}.json'), 'w', encoding='utf-8') as g: json.dump(items, g, ensure_ascii=False, separators=(',',':'))
json.dump({'tiles': len(tiles), 'stats': cnt}, open(os.path.join(OUT, '..', 'osm_stats.json'), 'w'))
print('done', len(tiles), dict(cnt))
