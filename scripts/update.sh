#!/usr/bin/env bash
# Rafraîchit les données des lieux à découvrir (à lancer chaque semaine).
# Usage : scripts/update.sh /chemin/vers/dossier-de-travail
# Prérequis : python3 avec pyosmium et shapely, git configuré avec droit d'écriture sur ce dépôt.
set -euo pipefail
WORK="$(cd "${1:-$(dirname "$0")/../..}" && pwd)"   # dossier qui contient raw/, work/, site/ (ce dépôt)
SITE="$WORK/site"; PY="${PYTHON:-$WORK/.venv/bin/python}"
mkdir -p "$WORK/raw" "$WORK/work/dt" "$WORK/work/osm"
# 1. Téléchargements (données ouvertes)
DT_URL=$(curl -fsSL "https://www.data.gouv.fr/api/1/datasets/5b598be088ee387c0c353714/" | "$PY" -c 'import json,sys; d=json.load(sys.stdin); print(next(r["url"] for r in d["resources"] if r["title"]=="datatourisme-place.csv"))')
curl -fSL --retry 3 -o "$WORK/raw/place.csv.tmp" "$DT_URL" && mv "$WORK/raw/place.csv.tmp" "$WORK/raw/place.csv"
curl -fSL --retry 3 -o "$WORK/raw/france.osm.pbf.tmp" https://download.openstreetmap.fr/extracts/europe/france-latest.osm.pbf && mv "$WORK/raw/france.osm.pbf.tmp" "$WORK/raw/france.osm.pbf"
[ -s "$WORK/raw/communes.geojson.gz" ] || curl -fSL -o "$WORK/raw/communes.geojson.gz" https://etalab-datasets.geo.data.gouv.fr/contours-administratifs/2025/geojson/communes-50m.geojson.gz
# 2. Construction dans un dossier neuf
cd "$WORK"
"$PY" scripts/build_dt.py
"$PY" scripts/build_osm.py
rm -rf "$WORK/work/v1.new"; "$PY" scripts/merge.py "$WORK/work/v1.new"
N=$(ls "$WORK/work/v1.new" | wc -l); [ "$N" -gt 500 ] || { echo "Construction suspecte ($N fichiers), arrêt"; exit 1; }
# 3. Publication : un seul commit (historique remplacé pour garder le dépôt léger)
rm -rf "$SITE/v1"; mv "$WORK/work/v1.new" "$SITE/v1"
cp scripts/build_dt.py scripts/build_osm.py scripts/merge.py "$SITE/scripts/"
cd "$SITE"
git checkout --orphan data-new && git add -A && git commit -qm "Données des lieux à découvrir — $(date +%F)"
git branch -D main && git branch -m main && git push -f origin main && git gc --prune=now -q
echo "Publié : $(date)"
