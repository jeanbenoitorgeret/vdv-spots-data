# Construit les tuiles DATAtourisme (z10) + vues d'ensemble (z6, z8) depuis datatourisme-place.csv
import csv, json, math, os, re, collections, sys
csv.field_size_limit(10**9)
SRC = os.path.join(os.path.dirname(__file__), '..', 'raw', 'place.csv')
OUT = os.path.join(os.path.dirname(__file__), '..', 'work')
Z = 10

CATS = [
  ('heberg', {'Accommodation','CamperVanArea'}),
  ('resto', {'FoodEstablishment'}),
  ('patri', {'CulturalSite','ReligiousSite','RemarkableBuilding','Castle','Museum','CityHeritage','TechnicalHeritage','ArcheologicalSite','DefenceSite','RemembranceSite','Church','Chapel','InterpretationCentre','RemarkableHouse','FortifiedSet','Ruins','MilitaryCemetery','ArtGalleryOrExhibitionGallery','House'}),
  ('nature', {'NaturalHeritage','ParkAndGarden','PicnicArea','Beach','PointOfView','Forest','Swamp','Bocage','WalkingTour','EducationalTrail','Tour','CyclingTour'}),
  ('prod', {'Producer','TastingProvider','Farm','Cellar','LocalProductsShop','CraftsmanShop','BoutiqueOrLocalShop','Store','Bakery','Tasting'}),
  ('loisir', {'SportsAndLeisurePlace','ActivityProvider','LeisureComplex','ThemePark','Cinema','Theater','EntertainmentAndEvent','SwimmingPool','EquestrianCenter','GolfCourse','NauticalCentre','PlayArea','SightseeingBoat','LeisureSportActivityProvider','CulturalActivityProvider','Library'}),
  ('info', {'TouristInformationCenter','LocalTouristOffice'}),
]
LABELS = {
 'Hotel':'Hôtel','HotelRestaurant':'Hôtel-restaurant','Guesthouse':"Chambre d'hôtes",'Camping':'Camping','CampingAndCaravanning':'Camping','CamperVanArea':'Aire camping-car',
 'SelfCateringAccommodation':'Gîte / meublé','RentalAccommodation':'Location de vacances','CollectiveAccommodation':'Hébergement de groupe','HolidayResort':'Village vacances',
 'StopOverOrGroupLodge':"Gîte d'étape",'Hut':'Refuge','Apartment':'Appartement','Accommodation':'Hébergement',
 'GourmetRestaurant':'Restaurant gastronomique','BrasserieOrTavern':'Brasserie','Restaurant':'Restaurant','FastFoodRestaurant':'Restauration rapide','BistroOrWineBar':'Bistrot / bar à vin','CafeOrTeahouse':'Café / salon de thé',
 'StreetFood':'Food-truck','BarOrPub':'Bar','FoodEstablishment':'Restauration',
 'Castle':'Château','Museum':'Musée','Church':'Église','Chapel':'Chapelle','ReligiousSite':'Site religieux','ArcheologicalSite':'Site archéologique','DefenceSite':'Site défensif',
 'RemembranceSite':'Lieu de mémoire','RemarkableBuilding':'Monument','RemarkableHouse':'Maison remarquable','CityHeritage':'Patrimoine urbain','TechnicalHeritage':'Patrimoine technique',
 'InterpretationCentre':"Centre d'interprétation",'FortifiedSet':'Ensemble fortifié','Ruins':'Ruines','MilitaryCemetery':'Cimetière militaire','ArtGalleryOrExhibitionGallery':"Galerie d'art",
 'CulturalSite':'Site culturel','House':'Patrimoine bâti',
 'NaturalHeritage':'Site naturel','ParkAndGarden':'Parc et jardin','PicnicArea':'Aire de pique-nique','Beach':'Plage','PointOfView':'Point de vue','Forest':'Forêt','Swamp':'Zone humide',
 'WalkingTour':'Randonnée','EducationalTrail':'Sentier découverte','CyclingTour':'Balade à vélo','Tour':'Itinéraire','Bocage':'Bocage',
 'Producer':'Producteur','TastingProvider':'Dégustation','Farm':'Ferme','Cellar':'Cave','LocalProductsShop':'Produits locaux','CraftsmanShop':'Artisan','Bakery':'Boulangerie',
 'BoutiqueOrLocalShop':'Boutique','Store':'Commerce','Tasting':'Dégustation',
 'ThemePark':"Parc à thème",'Cinema':'Cinéma','Theater':'Théâtre','SwimmingPool':'Piscine','EquestrianCenter':'Centre équestre','GolfCourse':'Golf','NauticalCentre':'Base nautique',
 'PlayArea':'Aire de jeux','SightseeingBoat':'Bateau promenade','LeisureComplex':'Complexe de loisirs','Library':'Médiathèque','SportsAndLeisurePlace':'Sport et loisirs',
 'ActivityProvider':'Activité','LeisureSportActivityProvider':'Activité sportive','CulturalActivityProvider':'Activité culturelle','EntertainmentAndEvent':'Animation',
 'TouristInformationCenter':'Office de tourisme','LocalTouristOffice':'Office de tourisme',
}
CHAINS = re.compile(r"\b(carrefour|intermarch|leclerc|super ?u\b|hyper ?u\b|u express|lidl|aldi|casino|auchan|spar\b|netto|franprix|monoprix|utile\b|g20|vival|coccinelle|proxi\b|cora\b|match\b|grand frais|biocoop|la vie claire|leader price|norma\b|action\b|gifi|noz\b|bricomarch|mr ?bricolage|weldom|gamm vert|jardiland|point vert|tabac presse|maison de la presse|relay\b)", re.I)
SMALL = {'de','du','des','la','le','les','et','en','au','aux','sur','sous','à','a',"d'","l'"}
def nice(name):
  n = re.sub(r'\s+',' ',name).strip()
  letters = [c for c in n if c.isalpha()]
  if letters and sum(c.isupper() for c in letters)/len(letters) > 0.8 and len(letters) > 3:
    out=[]
    for i,w in enumerate(n.lower().split(' ')):
      if i>0 and w in SMALL: out.append(w); continue
      w = re.sub(r"^(d'|l')(.)", lambda m: m.group(1)+m.group(2).upper(), w)
      out.append(w[:1].upper()+w[1:])
    n=' '.join(out)
  return n
def short(desc, lim=420):
  d = re.sub(r'\s+',' ',desc).strip()
  if len(d) <= lim: return d
  cut = d[:lim].rsplit(' ',1)[0]
  return cut.rstrip(',;:.') + '…'
def tile(lat, lon, z):
  n = 2**z
  x = int((lon+180)/360*n)
  y = int((1-math.asinh(math.tan(math.radians(lat)))/math.pi)/2*n)
  return x, y

tiles = collections.defaultdict(list)
ov = {6: collections.defaultdict(lambda:[0,0.0,0.0]), 8: collections.defaultdict(lambda:[0,0.0,0.0])}
stats = collections.Counter(); seen=set()
with open(SRC, newline='', encoding='utf-8') as f:
  for row in csv.DictReader(f):
    try: lat=float(row['Latitude']); lon=float(row['Longitude'])
    except: continue
    if not (-90<lat<90 and -180<lon<180) or (lat==0 and lon==0): continue
    classes = [k.split('#')[-1] for k in row['Categories_de_POI'].split('|') if 'datatourisme' in k]
    cs = set(classes)
    cat = next((c for c, s in CATS if cs & s), None)
    if not cat: stats['skip']+=1; continue
    # type le plus précis disponible
    typ = next((LABELS[k] for k in LABELS if k in cs), '')
    name = nice(row['Nom_du_POI'] or '')
    if not name: continue
    if cat == 'prod' and CHAINS.search(name): stats['chain']+=1; continue
    key=(name.lower(), round(lat,4), round(lon,4))
    if key in seen: stats['dup']+=1; continue
    seen.add(key)
    pc = row['Code_postal_et_commune'].split('#')
    commune = pc[1] if len(pc)>1 else ''
    webs=[]
    for c in row['Contacts_du_POI'].split('|'):
      for u in c.split('#',1)[-1].split('<>'):
        u=u.strip()
        if u.startswith('http') and 'google.com/maps' not in u and u not in webs: webs.append(u)
    web = next((u for u in webs if not re.search(r'facebook|instagram|booking|tripadvisor|airbnb|abritel|secure-hotel', u)), webs[0] if webs else '')
    labels = [c.split('#')[0] for c in row['Classements_du_POI'].split('|') if c.split('#')[0]][:3]
    uid = row['URI_ID_du_POI'].rsplit('/',1)[-1][:12]
    x,y = tile(lat,lon,Z)
    tiles[(x,y)].append([uid, name, cat, typ, round(lat,6), round(lon,6), commune, re.sub(r'\s+',' ',row['Adresse_postale']).strip()[:120], web, ' · '.join(labels), short(row['Description'] or '')])
    stats[cat]+=1
    for z in (6,8):
      t=tile(lat,lon,z); a=ov[z][t]; a[0]+=1; a[1]+=lat; a[2]+=lon

os.makedirs(os.path.join(OUT,'dt'), exist_ok=True)
for (x,y), items in tiles.items():
  with open(os.path.join(OUT,'dt',f'{x}_{y}.json'),'w',encoding='utf-8') as g: json.dump(items, g, ensure_ascii=False, separators=(',',':'))
json.dump({'tiles':len(tiles),'stats':stats}, open(os.path.join(OUT,'dt_stats.json'),'w'), ensure_ascii=False)
print(len(tiles), dict(stats))
