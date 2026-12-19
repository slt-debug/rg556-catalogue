# Catalogue RG556

Site qui permet de parcourir les jeux de la carte SD de l'Anbernic RG556 : PC, iPhone et console (manette).

En ligne : https://slt-debug.github.io/rg556-catalogue/ (GitHub Pages, publié à chaque envoi sur `main`).
Après une mise à jour : `git add -A`, `git commit`, `git push`, et le site se republie en 1 à 2 minutes.

## Mettre à jour le catalogue

1. Copier la carte SD (ou la mettre à jour) dans `D:\Informatique\Anbernic 556\SD RETROGAME`.
2. Lancer :

   ```powershell
   python build.py "D:\Informatique\Anbernic 556\SD RETROGAME"
   ```

   Le script écrit `site/data.js`, les jaquettes réduites (`site/covers/`) et les captures (`site/shots/`).
3. Si des jeux n'ont pas de genre de référence, ils sont listés dans `sans-genre.csv` : ajouter leur genre dans
   `genres-manuels.csv`, puis relancer `build.py`.

## Jaquettes manquantes (en ligne)

Les jeux sans image sur la carte reçoivent une jaquette de la base libretro-thumbnails :

```powershell
python jaquettes.py proposer
python jaquettes.py telecharger --tout
python build.py "D:\Informatique\Anbernic 556\SD RETROGAME"
```

`proposer` écrit `jaquettes-web.csv` (jeu, jaquette proposée, type de correspondance : exact, titre ou proche).
Mettre `non` dans la colonne `ok` refuse une jaquette ; supprimer alors `sources/jaquettes-web/<id>.png` et relancer
`build.py`. Les originaux (environ 430 Mo) restent sur le PC, seul le site réduit est publié.

## Voir le site sur le PC

```powershell
python -m http.server 8765 --directory site
```

Puis ouvrir http://localhost:8765 (ajouter `?console` pour essayer la navigation à la manette ou aux flèches).

## Corriger un genre

`genres-manuels.csv` (séparateur `;`) : `dossier;jeu;genre;sur`. Le genre doit être l'un de ceux de la liste
(Action / Plateforme, Combat, Beat'em up, Shoot'em up, Tir, Course, Sport, RPG, Aventure, Réflexion / Puzzle,
Stratégie, Autre). `sur` = `non` affiche ⚠ « à vérifier ». Ce fichier a toujours le dernier mot.

## Sources des genres

- Arcade : `sources/catver-mame2003.ini` (libretro, MAME 2003), noms dans `sources/noms-arcade.tsv`.
- Consoles : listes de genres de la base libretro (`sources/genre - *.dat`), reconnues par l'empreinte CRC du fichier
  ou par le titre.
- Le reste : classé à la main (genres-manuels.csv), dont 135 jeux marqués « à vérifier ».

## Touches en mode console

Croix ou stick : déplacer · A : fiche · B : retour (efface les filtres) · L1 / R1 : console précédente / suivante ·
Select : genres · Y : recherche. Au clavier : flèches, Entrée, Échap, Page préc. / suiv., `g`, `/`.
