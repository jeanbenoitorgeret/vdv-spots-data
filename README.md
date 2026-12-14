# Voix du Village — lieux à découvrir (données ouvertes)

Carreaux JSON des lieux touristiques et de proximité de France, utilisés par la carte « À découvrir » de [Voix du Village](https://voixduvillage.fr).

- `v1/t/{z}/{x}_{y}.json` : lieux d'un carreau (z10 ≈ 30 km, redécoupé en z11–z13 dans les villes denses ; liste dans `v1/meta.json` → `split`)
- `v1/s/{2 lettres}.json` : index de recherche des lieux phares
- `v1/overview_z{6..9}.json` : nombre de lieux par zone et par thème (petits zooms)
- `v1/meta.json` : date de génération, champs, statistiques

## Sources et licences
- **OpenStreetMap** — © les contributeurs OpenStreetMap. Cette base est une *base de données dérivée* d'OpenStreetMap, publiée sous **Open Database License (ODbL) 1.0** : https://opendatacommons.org/licenses/odbl/1-0/ — https://www.openstreetmap.org/copyright
- **DATAtourisme** — plateforme nationale des données touristiques (ADN Tourisme / offices de tourisme), **Licence Ouverte Etalab 2.0** : https://www.datatourisme.fr
- **Contours des communes** — Etalab / IGN Admin Express, Licence Ouverte 2.0 (sert uniquement à rattacher chaque lieu à sa commune).

Les photos affichées dans l'application ne sont pas stockées ici : elles viennent de Wikimedia Commons, avec auteur et licence affichés.

## Mise à jour
`scripts/update.sh <dossier>` refait toute la chaîne : téléchargement de DATAtourisme (data.gouv.fr) et de l'extrait OpenStreetMap France, fusion des doublons, découpage en tuiles, puis publication (un seul commit, l'historique est remplacé pour garder le dépôt léger). Environ 15 minutes, aucun service payant.

Rafraîchissement prévu chaque semaine. `ci/update.yml` est le modèle GitHub Actions équivalent, à activer dans `.github/workflows/` quand le jeton aura le droit « workflow ».
