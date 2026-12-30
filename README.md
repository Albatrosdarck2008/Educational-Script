# Oakenwhirl

Aventure ASCII infinie en Python pour terminal Windows. Lance avec `python Oakenwhirl.py` (Python 3, aucune dépendance). La touche **H** ouvre la liste complète des commandes.

## Fluidité et nouvelles mécaniques

- Les zombies ont été supprimés pour alléger la simulation nocturne. Le cycle jour/nuit dure désormais **1 000 actions** (500 jour, 500 nuit) et reste purement visuel.
- Les vaches sont très rares (maximum une par chunk). Elles font de petits déplacements occasionnels et se replacent après 20 actions hors écran, sans balayage complet de la carte.
- L'atelier **C** permet de fabriquer un portail (5 cristaux) ou une fusée (10 cristaux). **U** pose une fusée; une autre pression sur U lance le voyage. Sur la Lune, récupère une fusée avec Espace, repose-la avec U puis réutilise U pour rentrer.
- Les stations lunaires `Λ` servent désormais de relais : scanner des filons de sélénite, échanger des gemmes contre sélénite, recharger la vie et fouiller des coffres de ravitaillement. Des pièges protègent parfois le camp.
- La sélénite minée avec Espace permet, avec une armure équipée, de devenir invisible pendant 30 actions (`V`).
- **Y** ouvre la console Admin. Code debug : `OAKEN-ADMIN-2026`, qui ajoute un milliard de chaque ressource et objet.

L'eau reste infranchissable et incassable. La Terre et la Lune gardent leurs mondes séparés.
