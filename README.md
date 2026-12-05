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

## Règles de rédaction des épisodes (à suivre par la tâche quotidienne)
Décision du 30/11/2026 après le pilote (76 s : 1,6 % des spectateurs jusqu'au bout, la plupart partis dans les 3 premières secondes) :
- **Format court, phase de croissance** : 30 à 40 s, 5 à 7 scènes, 70 à 95 mots de narration au total.
- **Première image = la chute** : scène `hook` avec les lignes à `t: 0` (affichées instantanément), compteur avec `from` proche de `to`. Première phrase ≤ 10 mots : la chute ou la question qui l'annonce.
- Un changement visuel toutes les 3 à 5 s (le rendu ajoute un zoom « punch » à chaque nouveau plan).
- Tutoiement, ton vivant ; fin : question à commenter + « abonne-toi pour le prochain prix ».
- Titre ≤ 100 caractères avec les mots recherchés (« prix », le produit, l'année).
- Éviter tabac, alcool, jeux d'argent (diffusion restreinte sur TikTok).
- **Rythme : 2 vidéos par jour** (12h17 et 18h17) → garder **4 fiches prêtes** non publiées en permanence.
- **Sources** : privilégier la source officielle en direct (CRE, URSSAF, INSEE, ministères, service-public.fr). Un comparateur ou un média ne sert qu'en appui, en citant la source officielle qu'il reprend.
- **Fin d'épisode = teaser du suivant** : la scène `outro` annonce le sujet de l'épisode suivant (champ `next`, ex. « Demain : le vrai prix d'une maison neuve ») et la narration finit par « abonne-toi pour ne pas le rater ». Le sujet annoncé doit être le prochain épisode prévu dans la file.
- **Épisodes argent / placements (PEA, SCPI, assurance-vie, Livret A, crédit)** : purement pédagogiques, chiffres officiels (AMF, Banque de France, service-public.fr, impots.gouv). Jamais de conseil ni de recommandation (« achète », « le meilleur placement »), jamais de marque ou plateforme citée en promotion, risques toujours rappelés (« le capital n'est pas garanti » quand c'est le cas). Pas de crypto, trading, forex ni produits dérivés. Alterner avec les épisodes conso (environ 1 sur 3).
- **Accroche centrée sur « toi » (bilan du 04/12, 4 vidéos)** : seul l'épisode salaire (« Ton salaire 2 000 € net, ton patron paie 3 257 € ») retient (9,9 s de visionnage moyen, 5,4 % de visionnage complet) ; électricité et eau, accroches abstraites en pourcentage, perdent les spectateurs en 3–4 s. Donc : première image = UN seul gros chiffre en euros qui concerne directement le spectateur (« ton », « tu paies », « il te reste »), pas de pourcentage ni de concept abstrait en ouverture, maximum 2 lignes de texte à l'écran sur la première image. Privilégier les sujets qui touchent la poche du spectateur (salaire, impôts, épargne, crédit, courses du quotidien).
- **Contrôle visuel obligatoire avant publication** : après le push, récupérer la vidéo de test avec voix (branche `apercu`, `git fetch origin apercu`), extraire une image toutes les 3 s avec ffmpeg et les regarder. Refuser et corriger tout épisode où : le visuel ne correspond pas au sujet (ex. jauge de réservoir pour un sujet qui n'est pas un plein), un sous-titre coupe une phrase de façon bizarre, du texte déborde ou se chevauche, plus d'un tiers de l'écran est vide, ou un chiffre affiché ne colle pas avec ce que dit la voix.
- **Pas de jauge `stack` par défaut** : ne l'utiliser que si le sujet se décompose vraiment en parts d'un total (facture, plein, salaire). Pour une comparaison (ex. deux régions), utiliser `summary` ou `hook` avec deux gros chiffres.
