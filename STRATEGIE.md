# Le Vrai Prix — stratégie (mise à jour du 30/11/2026)

## 1. Concept retenu

**« Le Vrai Prix » : chaque jour, un prix du quotidien décortiqué en un peu plus d'une minute (62–75 s), sources officielles à l'appui.**

Décisions du 30/11/2026 : format > 1 minute (éligible TikTok Creator Rewards, reste un Short YouTube jusqu'à 3 min) ; gestion 100 % déléguée (Claude écrit les épisodes, GitHub Actions produit et publie) ; pas de chaîne d'ambiance type cheminée (risque de démonétisation de toute la chaîne).
Plein de diesel, baguette, maison neuve, voiture d'occasion, salaire, facture d'électricité…
Une barre se remplit, chaque part s'affiche avec son montant, et un chiffre inattendu sert d'accroche.

### Comparaison des trois concepts étudiés

| Critère (1 à 5) | A. Le Vrai Prix (prix décortiqués) | B. Quiz « Devine… » | C. Animation « Et si… » |
|---|---|---|---|
| Exemples publics | Heureka (@heureka, éco/prix FR, sans visage) ; niches « finance » et « comparaisons » jugées très automatisables par l'analyse eliro.pro | TriviawithIbiza (Short quiz logos ≈ 4,6 M vues, source typito.com) ; JackSucksAtGeography (Short « devine le pays en émojis » ≈ 7 M vues, source gist.ly) | Zack D. Films (@zackdfilms, Shorts d'animation 3D) |
| Pourquoi ça marche | Chiffre-choc vérifiable, sentiment d'injustice/surprise, on l'envoie à quelqu'un | Le spectateur joue, commente son score | Curiosité visuelle, universel, sans langue |
| Partage | 4 | 4 | 5 |
| 30 épisodes différents | 5 (backlog illimité, données publiques) | 5 | 3 |
| Coût par vidéo | 0 € (tout local) | 0 € | élevé (3D ou vidéo IA payante) |
| Droits | 5 (données publiques + visuels générés par le code) | 2 (logos = marques ; drapeaux OK) | 3 (dépend des outils IA, déclaration de contenu synthétique) |
| Revenus possibles | 4 (thème argent/conso, affiliation et sponsors cohérents) | 2 | 3 |
| Risque « contenu non authentique » YouTube | modéré : chaque épisode = recherche et données propres | élevé : gabarit identique | modéré |
| **Total** | **27** | 18 | 17 |

Limite honnête : je n'ai pas pu regarder les vidéos elles-mêmes depuis mon espace de travail (pas d'accès YouTube/TikTok direct). Les chiffres de vues viennent des articles cités. Le module de veille (`YOUTUBE_API_KEY`) enregistrera chaque jour les Shorts récents les plus vus sur nos mots-clés pour une analyse fondée sur des données réelles.

Atout spécifique : ton expérience d'économiste de la construction et du secteur auto permet des épisodes (maison neuve, voiture d'occasion) que les chaînes génériques ne savent pas faire. C'est aussi la meilleure protection contre la règle YouTube sur le contenu « produit en masse ».

### Plateformes : les deux, YouTube Shorts comme base
- **YouTube Shorts** = base automatisée : API officielle de publication + API Analytics (rétention, partages, abonnés par vidéo).
- **TikTok** = diffusion en parallèle, en mode **brouillon** (la vidéo arrive dans ta boîte TikTok, tu valides en 2 taps) tant que l'appli n'est pas auditée.

### Nom, bio, 10 épisodes
- Nom : **Le Vrai Prix** (vérifier la disponibilité des @levraiprix / @le.vrai.prix).
- Bio : « Où va vraiment ton argent ? Un prix décortiqué chaque jour, sources à l'appui. »
- Épisodes : 1 plein de diesel (pilote, fait) · 2 baguette · 3 maison neuve 100 m² · 4 voiture d'occasion à 10 000 € · 5 salaire brut → coût employeur → net · 6 facture d'électricité · 7 paquet de cigarettes · 8 place de cinéma · 9 smartphone à 1 000 € · 10 billet de TGV · 11 café en terrasse (détail et sources à trouver dans `backlog.yaml`).

## 2. Règles officielles vérifiées (29/11/2026)

**Publication automatique**
- YouTube : les vidéos envoyées par un projet API non vérifié (créé après le 28/07/2020) sont verrouillées en privé ; il faut passer l'audit de conformité via le formulaire « YouTube API Services – Audit and Quota Extension Form ». Quota par défaut : 100 envois/jour. Une vidéo verrouillée ne peut pas être rendue publique ensuite → le pipeline refuse d'envoyer tant que `api_project_audited: false`.
- TikTok : sans audit, tout contenu publié par l'API est privé (SELF_ONLY), 5 utilisateurs max par 24 h, compte privé obligatoire. Plafond ≈ 15 posts/jour/compte. → mode brouillon par défaut.

**Monétisation**
- YouTube (YPP) : aujourd'hui 1 000 abonnés + 10 M de vues Shorts qualifiées sur 90 jours (ou 4 000 h de visionnage). **À partir du 1er février 2027**, les nouveaux candidats devront avoir 20 M de vues Shorts sur 90 jours (ou 8 000 h). Les conditions de février 2027 sont à accepter dans YouTube Studio avant le 31/01/2027 pour les membres existants.
- YouTube « contenu non authentique » (ex-contenu répétitif, renommé le 15/07/2025) : le contenu produit en masse ou fait sur un gabarit avec peu de variation n'est pas monétisable. Notre réponse : données et angle propres à chaque épisode, commentaire d'expert, pas de narration identique.
- TikTok Creator Rewards : disponible en France ; 18 ans, 10 000 abonnés, 100 000 vues sur 30 jours, vidéos **d'au moins 1 minute**. Notre format de 62–75 s y est éligible.

## 3. Test sur 30 jours
- Rythme : 1 épisode par jour sur YouTube + TikTok (brouillon), lancé à 18 h 30.
- Variables testées, réparties à parts égales : type d'accroche (chiffre-choc / question / comparaison), durée (< 30 s / 30–45 s / 45–60 s), catégorie (énergie, logement, auto, alimentation, travail…).
- Mesures (YouTube Analytics, à J+3 puis J+7) : % moyen regardé, durée moyenne, partages, abonnés gagnés, vues. À relever à la main dans Studio si l'API ne l'expose pas : « regardé vs balayé ».
- Règle de décision : aucune conclusion sous 4 vidéos par variante (`MIN_SAMPLES`) ; ensuite, le sélecteur favorise automatiquement les variantes qui marchent sans abandonner les autres (`python -m usine report`).
- Quand une vidéo perce (> 3× la médiane de la chaîne) : on note son accroche, le moment où la courbe de rétention décroche, et on produit une suite sur le même mécanisme (même catégorie ou même type de surprise).

## 4. Revenus
**Piste 1 — dès une petite audience : affiliation contextuelle.** Un lien par épisode vers un service directement lié (ex. comparateur d'énergie pour l'épisode électricité, simulateur de crédit pour la maison). À mettre en place : un statut pour facturer (ex. micro-entreprise), l'inscription à des programmes d'affiliation dont tu vérifies les conditions, la mention « lien affilié / publicité » exigée par la loi française sur l'influence commerciale, un lien en bio (TikTok l'autorise selon conditions de compte) et en description YouTube. Mesure : liens courts avec UTM par épisode → clics / vues, puis conversions dans le tableau de bord du programme.

**Piste 2 — chaîne installée : partenariats de marque + programmes des plateformes.** Une série « Le Vrai Prix de… » sponsorisée par une marque du secteur (énergie, banque, assurance), puis le partage de revenus YouTube Shorts une fois les seuils YPP atteints, et TikTok Creator Rewards avec des versions de plus d'une minute. Mesure : CPM négocié ou forfait par vidéo vs vues moyennes ; revenus YPP par 1 000 vues dans Studio.

Aucun seuil ni gain n'est inventé : seuls les seuils officiels ci-dessus sont cités, et les gains seront mesurés sur nos propres données.

## 5. Coût par vidéo
| Poste | Solution actuelle | Coût |
|---|---|---|
| Visuels | Dessinés par le code (Pillow) | 0 € |
| Musique | Générée par le code | 0 € |
| Voix | Piper (local, gratuit) | 0 € |
| Montage / QC | ffmpeg | 0 € |
| Publication / stats | API officielles | 0 € |
| Écriture des fiches | Moi (Claude) dans nos sessions ; option API LLM payante désactivée | 0 € tant que non activée |
| Machine qui tourne | Ton ordinateur ; un petit serveur serait payant (non engagé) | 0 € |

## 6. Étapes à faire une seule fois (toi)
1. Créer la chaîne YouTube et le compte TikTok « Le Vrai Prix » (nom + bio ci-dessus).
2. Google Cloud : projet, activer YouTube Data API v3 + YouTube Analytics API, identifiant OAuth « bureau », clé API → `secrets.env`, puis `python -m usine auth-youtube`.
3. Envoyer le formulaire d'audit YouTube API (sans lui, pas de publication publique automatique).
4. TikTok for Developers : appli + Login Kit + Content Posting API, puis demande d'audit (pour passer du brouillon à la publication directe).
5. Sur la machine qui produit : installer Piper + le modèle français `fr_FR-siwis-medium` dans `models/`.

## Sources
- YouTube videos.insert : https://developers.google.com/youtube/v3/docs/videos/insert
- Quotas et audits YouTube : https://developers.google.com/youtube/data/guides/quota_and_compliance_audits
- TikTok Direct Post : https://developers.tiktok.com/doc/content-posting-api-reference-direct-post
- TikTok Content Sharing Guidelines : https://developers.tiktok.com/doc/content-sharing-guidelines
- YPP (FR) : https://support.google.com/youtube/answer/72851?hl=fr
- Changements YPP 2027 : https://blog.youtube/news-and-events/new-opportunities-to-earn-and-changes-to-the-youtube-partner-program/
- Politique de monétisation (contenu non authentique) : https://support.google.com/youtube/answer/1311392
- TikTok Creator Rewards (annonce) : https://newsroom.tiktok.com/introducing-the-new-creator-rewards-program
- Exemples : https://www.youtube.com/@heureka · https://www.youtube.com/@zackdfilms · https://typito.com/blog/quiz-channel · https://gist.ly/youtube-summarizer/discovering-countries-a-journey-through-geography-quizzes · https://eliro.pro/blog/faceless-youtube-shorts-niches-2026
