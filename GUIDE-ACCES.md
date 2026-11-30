# Guide des accès — à faire une seule fois


Les secrets (mots de passe, clés) ne passent jamais dans la conversation. Tu les colles directement dans GitHub.

---

## A. GitHub (10 min) — après la connexion GitHub sur claude.ai

1. **Jeton pour que le robot range les connexions**
   - Va dans github.com → photo de profil → Settings → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token.
   - Nom : `le-vrai-prix-bot`. Expiration : 1 an.
   - Repository access : Only select repositories → `le-vrai-prix`.
   - Permissions → Repository permissions → **Secrets : Read and write**.
   - Clique sur Generate, puis copie le jeton.
2. **Ranger le jeton**
   - Va dans le dépôt `le-vrai-prix` → Settings → Secrets and variables → Actions → New repository secret.
   - Nom : `GH_PAT`, valeur : le jeton copié.

## B. YouTube (20 min, sur ordinateur)

1. Ouvre console.cloud.google.com avec le compte Google de la chaîne. Crée un projet nommé `le-vrai-prix`.
2. Va dans **API et services → Bibliothèque** et active :
   - **YouTube Data API v3** ;
   - **YouTube Analytics API**.
3. Va dans **Google Auth Platform** (écran de consentement OAuth) :
   - **Branding** :
     - nom : Le Vrai Prix ;
     - e-mail d'assistance : le tien ;
     - page d'accueil : `https://mathyskerrad2206-max.github.io/LE-VRAI-PRIX/` ;
     - règles de confidentialité : `https://mathyskerrad2206-max.github.io/LE-VRAI-PRIX/privacy.html` ;
     - conditions : `https://mathyskerrad2206-max.github.io/LE-VRAI-PRIX/terms.html`.
   - **Audience** : choisis Externe, puis clique sur **Publier l'application** (passage en production). Sinon, la connexion expire tous les 7 jours.
   - **Accès aux données** : ajoute les champs d'application `youtube.upload`, `youtube.force-ssl` et `yt-analytics.readonly`.
4. Va dans **Clients → Créer un client** :
   - type : **Application Web** ;
   - URI de redirection autorisé : `https://mathyskerrad2206-max.github.io/LE-VRAI-PRIX/callback.html`.

   Copie l'ID client et le code secret.
5. Va dans **Identifiants → Créer → Clé API**. Restreins-la à YouTube Data API v3, puis copie-la.
6. Dans GitHub (dépôt → Settings → Secrets → Actions), crée :
   - `YOUTUBE_CLIENT_ID` ;
   - `YOUTUBE_CLIENT_SECRET` ;
   - `YOUTUBE_API_KEY`.
7. **Connexion** : dépôt → onglet **Actions** → « Connexion d'un compte » → Run workflow.
   - Choisis youtube, sans code. Ouvre l'exécution : le journal affiche un lien.
   - Ouvre ce lien et choisis la chaîne Le Vrai Prix. Google affiche « application non validée » : clique sur Paramètres avancés → Accéder à Le Vrai Prix → Autoriser.
   - La page affiche un code. Copie-le.
   - Relance « Connexion d'un compte » : youtube + le code. C'est terminé.
8. **Audit (obligatoire pour publier en public)** : formulaire « YouTube API Services – Audit and Quota Extension Form » (https://support.google.com/youtube/contact/yt_api_form). Réponses prêtes plus bas, section D.

## C. TikTok (15 min, sur ordinateur)

1. Va sur developers.tiktok.com et connecte-toi avec le compte TikTok Le Vrai Prix. Ensuite : Manage apps → Connect an app.
2. Remplis la fiche :
   - nom : Le Vrai Prix ;
   - catégorie : Entertainment ;
   - description : texte de la section D ;
   - Terms of Service URL : `https://mathyskerrad2206-max.github.io/LE-VRAI-PRIX/terms.html` ;
   - Privacy Policy URL : `https://mathyskerrad2206-max.github.io/LE-VRAI-PRIX/privacy.html` ;
   - plateforme : **Web**, site `https://mathyskerrad2206-max.github.io/LE-VRAI-PRIX/`.
3. Ajoute les produits :
   - **Login Kit**, avec comme redirect URI `https://mathyskerrad2206-max.github.io/LE-VRAI-PRIX/callback.html` ;
   - **Content Posting API**, en cochant **Direct Post**.
4. Scopes : `user.info.basic`, `video.upload`, `video.publish`, `video.list`.
5. Dans GitHub, crée les secrets `TIKTOK_CLIENT_KEY` et `TIKTOK_CLIENT_SECRET`.
6. **Sandbox** (pour tester tout de suite) : crée un Sandbox et ajoute ton compte TikTok comme utilisateur cible. Fais ensuite la même connexion qu'à l'étape B7, en choisissant tiktok.
7. **Submit for review** : il faut joindre la vidéo de démonstration que je prépare. Une fois l'appli validée, il faut demander l'**audit Content Posting API** pour publier en public sans passer par les brouillons.

## D. Textes à copier-coller

**Description de l'appli (TikTok et Google)**
> Private publishing tool used only by the creator of the French educational series "Le Vrai Prix" for his own YouTube channel and TikTok account. It uploads one original, fact-checked short video per day (price breakdowns of everyday products from official public data, with sources in the description), and reads basic statistics of these videos (views, shares, watch time) to choose the next topics. No other users, no data collection about viewers.

**Formulaire d'audit YouTube — réponses principales**
- **Type d'organisation** : Individual creator.
- **Utilisation de l'API** :
  > The client uploads videos to my own channel only (videos.insert, 1 upload/day) and reads my own channel's analytics (YouTube Analytics API) to decide the next topics. There are no other users. Videos are original content generated by my own pipeline (visuals drawn by code, original music, French synthetic voice) based on official public data cited in each description.
- **Quota** : the default quota of 10,000 units/day is sufficient.
- **Liens** :
  - page d'accueil : `https://mathyskerrad2206-max.github.io/LE-VRAI-PRIX/` ;
  - règles de confidentialité : `https://mathyskerrad2206-max.github.io/LE-VRAI-PRIX/privacy.html` ;
  - code source : `https://github.com/mathyskerrad2206-max/LE-VRAI-PRIX`.
- **Démonstration** : le code source est public, avec les vidéos produites (onglet Actions).

## E. Passer en publication automatique

Quand YouTube a accepté l'audit :
- dans `config.yaml`, mettre `api_project_audited: true` (je m'en occupe) ;
- dans GitHub → Settings → Variables, créer la variable `MODE` = `auto`.

À partir de là, une vidéo est publiée chaque jour à 18 h 17 sans aucune action de ta part.
