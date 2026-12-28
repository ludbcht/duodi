# Duodi

Une histoire, une actu, chaque jour à minuit.

- `index.html` : le site entier, avec 31 histoires (du 28 décembre 2026 au 27 janvier 2027).
- `actus/AAAA-MM-JJ.json` : l'actu de chaque jour, déposée la veille au soir par Claude.
- `histoires/AAAA-MM-JJ.json` : les histoires à partir du 28 janvier 2027.

Pour corriger un texte, modifiez le fichier du jour. Pour retirer une actu, supprimez son fichier : le site affiche alors la précédente.
- `sw.js`, `manifest.webmanifest`, `icones/` : installation sur l'écran d'accueil et lecture hors ligne.
- `audio/` : la voix enregistrée des sujets en cours (Supertonic 3, licence OpenRAIL-M). `outils/voix.py` la fabrique.
