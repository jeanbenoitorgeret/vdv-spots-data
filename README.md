# Voix du Village — lieux à découvrir (données ouvertes)

Carreaux JSON des lieux touristiques et de proximité de France, utilisés par la carte « À découvrir » de [Voix du Village](https://voixduvillage.fr).

Deux versions sont publiées côte à côte :
- **`v2/` (actuelle, décembre 2026)** : version enrichie, environ 880 000 lieux, avec photos créditées, horaires et descriptions supplémentaires.
- `v1/` (ancienne) : gardée telle quelle pendant la transition, pour les applis pas encore mises à jour.

## Contenu d'une version
- `t/{z}/{x}_{y}.json` : lieux d'un carreau (z10 ≈ 30 km, redécoupé en z11–z13 dans les villes denses ; liste dans `meta.json` → `split`)
- `s/{2 lettres}.json` : index de recherche (lieux phares, patrimoine et nature ajoutés, chambres d'hôtes)
- `overview_z{6..9}.json` : nombre de lieux par zone et par thème (petits zooms)
- `meta.json` : date de génération, champs, statistiques

Champs d'un lieu (v2) : id, nom, thème, type, lat, lon, commune, adresse, site web, téléphone, horaires, Wikidata, Wikipédia, photo, labels, description, rang, sources (une lettre par source : d, o, m, w, v), crédit de la photo (si photo d'un office de tourisme).

## Sources et licences
- **OpenStreetMap** (lettre `o`) — © les contributeurs OpenStreetMap. Cette base est une *base de données dérivée* d'OpenStreetMap, publiée sous **Open Database License (ODbL) 1.0** : https://opendatacommons.org/licenses/odbl/1-0/ — https://www.openstreetmap.org/copyright
- **DATAtourisme** (lettre `d`) — plateforme nationale des données touristiques (ADN Tourisme / offices de tourisme), **Licence Ouverte Etalab 2.0** : https://www.datatourisme.fr — lieux, descriptions, horaires et, depuis la v2, photos issues du fichier complet. **Chaque photo est affichée avec son crédit** (auteur ou office de tourisme producteur, champ `credits` de DATAtourisme), qui figure dans le dernier champ du lieu.
- **Ministère de la Culture** (lettre `m`) — base Mérimée (monuments historiques), base des lieux culturels, Muséofile (musées de France), jardins remarquables, **Licence Ouverte 2.0** : https://data.culture.gouv.fr — nouveaux lieux, descriptions et labels « Monument Historique », « Musée de France », « Jardin remarquable ».
- **Wikidata** (lettre `w`) — **CC0 1.0** (domaine public) : https://www.wikidata.org — nouveaux lieux de patrimoine et de nature, liens vers les photos.
- **Wikimedia Commons** — les photos liées par Wikidata ne sont pas stockées ici : l'application les charge depuis Commons et affiche **l'auteur et la licence propres à chaque fichier** (souvent CC BY-SA), avec un lien vers la page de la photo.
- **Overture Maps Foundation** (lettre `v`) — Overture Maps « places », **CDLA-Permissive-2.0** : https://docs.overturemaps.org/attribution/ — https://cdla.dev/permissive-2-0/ . Sélection sévère : confiance ≥ 0,8, lieux non fermés, sources Meta / Foursquare / AllThePlaces, sans chaînes ni noms de sociétés, dédoublonnés avec les autres sources ; téléphones au format français.
- **Contours des communes** — Etalab / IGN Admin Express, Licence Ouverte 2.0 (sert uniquement à rattacher chaque lieu à sa commune).

Non utilisée : l'annuaire de l'Agence Bio (contient des noms de particuliers).

## Mise à jour
`scripts/update.sh <dossier>` refait la chaîne de base v1 (DATAtourisme + OpenStreetMap). L'enrichissement v2 (`scripts/enrich_fr.py`) ajoute ensuite le Ministère de la Culture, Wikidata, Overture et les photos/horaires du fichier complet DATAtourisme. Aucun service payant.
