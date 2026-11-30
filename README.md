# Le Vrai Prix — usine à Shorts automatique

Chaîne quotidienne : veille → sélection → vérification des sources → script → voix et visuels → montage → contrôle qualité → publication → statistiques.

## Qui fait quoi
| Quand | Qui | Quoi |
|---|---|---|
| Chaque matin | Claude (tâche planifiée) | Recherche le sujet, vérifie les sources, écrit la fiche `episodes/NNN-*.yaml`, la teste et la pousse ici |
| Chaque jour à 18 h 17 | GitHub Actions (`production.yml`) | Voix off (Piper), montage 1080×1920 > 1 min, contrôle qualité, publication YouTube + TikTok, statistiques, historique |
| Chaque lundi | Claude | Bilan du test (`python -m usine report`) et ajustement des sujets |
| Une seule fois | Mathys | Les accès : voir `GUIDE-ACCES.md` |

Coût actuel : **0 € par vidéo** (dépôt public = GitHub Actions gratuit ; voix, visuels et musique générés localement). Aucun service payant n'est activé.

## Commandes
```bash
python -m usine run                  # prochain épisode, mode test (rien n'est publié)
python -m usine run --mode auto      # publie si accès + audits + sources revérifiées en ligne
python -m usine run --episode ep001
python -m usine verify ep001 --online
python -m usine report               # bilan par variante (accroche, catégorie, durée)
python tests/test_pipeline.py        # garde-fous
```
Sur GitHub : onglet Actions → « Production quotidienne » → Run workflow (mode test ou auto).

## Garde-fous qui bloquent la publication
- chiffre affiché sans fait sourcé, calcul faux, somme des parts ≠ total ;
- en mode auto : un fait dont aucune source n'est confirmée en ligne, ou un extrait qui a disparu de sa page ;
- média externe sans licence couvrant modification + redistribution + usage commercial, ou sans preuve ;
- vidéo ≠ 1080×1920, sans son, durée hors 61–179 s, écran noir, texte < 40 px ;
- déjà publié (même épisode ou même fichier) ; quota du jour atteint ;
- YouTube non audité (la vidéo serait verrouillée en privé) ; TikTok « direct » non audité (→ brouillon).

Historique : `data/usine.sqlite` (videos, publications, stats, errors, inspirations). Vidéos : artefacts de chaque exécution (30 jours).
Polices Inter : licence SIL OFL 1.1 (`assets/fonts/LICENSE-Inter.txt`).
