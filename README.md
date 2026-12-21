# A24 Films — addon Stremio

Trois catalogues dans Stremio : **Dernières sorties**, **Prochainement** et **Depuis 2013** (ordre chronologique).
Les données viennent de TMDB et sont régénérées chaque nuit par GitHub Actions, puis servies par GitHub Pages.
Pas de serveur, et c'est gratuit.

L'addon ne fournit que la liste des films. Les fiches s'affichent via Cinemeta, et les sources via les autres addons que tu as installés.

## Installation (environ 10 min, une seule fois)

1. **Clé TMDB** : crée un compte sur themoviedb.org, puis va dans Paramètres → API et demande une clé (usage personnel, gratuit).
   Copie la « Clé d'API » (v3) ou le « Jeton d'accès en lecture » (v4). Les deux fonctionnent.
2. **Dépôt GitHub** : crée un dépôt **public** (par exemple `stremio-a24`), puis envoie-y tout le contenu de ce dossier.
3. **Secret** : dans le dépôt, va dans Settings → Secrets and variables → Actions → *New repository secret*.
   Nomme-le `TMDB_API_KEY` et colle ta clé comme valeur.
4. **Premier lancement** : onglet Actions → « Mise à jour liste A24 » → *Run workflow*.
   Attends que la coche verte apparaisse : le dossier `docs/` est alors créé.
5. **Pages** : Settings → Pages → Source : *Deploy from a branch*, branche `main`, dossier `/docs`.
6. **Dans Stremio** : colle l'adresse ci-dessous dans la barre de recherche des addons (ou ouvre-la dans un navigateur, en remplaçant `https://` par `stremio://`).
   ```
   https://TON-PSEUDO.github.io/stremio-a24/manifest.json
   ```

Comme l'addon est lié à ton compte, il apparaît aussi sur Android et Android TV.

## Personnaliser

- **Langue** : `LANG_TMDB` dans `generate.py` (`fr-FR` par défaut).
- **Heure de mise à jour** : ligne `cron` dans `.github/workflows/update.yml`.
- **Autre studio** : remplace `"A24"` dans `find_a24_id()`, par exemple par `"NEON"`, `"Blumhouse Productions"` ou `"Studio Ghibli"`.

## Bon à savoir

- La liste correspond à ce que TMDB rattache à A24 (production, et la plupart des films distribués). Quelques films distribués seulement peuvent manquer.
- GitHub désactive les tâches planifiées d'un dépôt resté inactif 60 jours. Le commit quotidien du bot (la date de mise à jour change chaque jour) maintient le dépôt actif.
