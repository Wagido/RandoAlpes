# RandoAlpes

Carte 3D des Alpes françaises et du versant italien, avec les itinéraires de
[camptocamp.org](https://www.camptocamp.org/) : filtres par activité, cotation,
altitude, dénivelé et orientation, traces GPS, accès et refuges.

**Site : https://wagido.github.io/RandoAlpes/**

Pour partager une course, ouvrez sa fiche et cliquez sur **Partager** : le lien
ouvre directement la carte sur cette course.

## D'où viennent les données

| Quoi | Source | Comment |
|---|---|---|
| Relief en France | IGN, RGE ALTI | tuiles pré-calculées dans `tiles/dem` (~7 m en montagne) |
| Relief en Italie | Copernicus DEM GLO-30 | idem, fondu le long de la frontière |
| Photos en France | IGN, orthophotos | chargées en direct depuis la Géoplateforme (jusqu'à 20 cm) |
| Photos en Italie | Sentinel-2 cloudless 2023 (EOX) | chargées en direct (~10 m) |
| Itinéraires | API camptocamp | `data/`, mis à jour chaque semaine par un robot |

## Mise à jour automatique

Le robot `.github/workflows/camptocamp.yml` tourne chaque lundi matin. Il
télécharge la liste des courses, puis le détail (trace, accès, refuges) des
courses nouvelles ou modifiées, et enregistre le résultat dans `data/`.
GitHub Pages republie ensuite le site tout seul.

- Lancer à la main : onglet **Actions** → *Mise à jour camptocamp* → **Run workflow**.
- En cas d'échec, rien n'est enregistré : le site garde les données précédentes.
- GitHub suspend les robots planifiés d'un dépôt sans activité depuis 60 jours.
  Si cela arrive, un clic sur **Enable workflow** dans l'onglet Actions suffit.

Le relief ne change pas et n'est pas recalculé par le robot. Les scripts qui
l'ont produit sont dans `scripts/relief/` pour mémoire.

## Fichiers

- `index.html` : la page (MapLibre GL JS).
- `data/routes.json` : une ligne par course (position, cotations, altitude…).
- `data/tracks/NN.json` : traces GPS simplifiées et accès, répartis en 16 fichiers.
- `data/waypoints.json` : points d'accès, refuges et gîtes.
- `tiles/dem/{z}/{x}/{y}.webp` : relief au format *terrarium*.
- `tiles/mask/` : masque France / étranger pour choisir la source des photos.

## Licences

- Relief et orthophotos © IGN, Licence Ouverte 2.0.
- Copernicus DEM GLO-30 © DLR e.V. 2010-2014 et © Airbus Defence and Space GmbH
  2014-2018, fourni dans le cadre du programme Copernicus par l'ESA.
- Sentinel-2 cloudless 2023 par EOX IT Services GmbH (données Copernicus
  Sentinel modifiées 2023), **CC BY-NC-SA 4.0 : usage non commercial uniquement**.
- Itinéraires © contributeurs camptocamp.org, CC BY-SA 3.0. Les données de
  `data/` sont redistribuées sous la même licence.
