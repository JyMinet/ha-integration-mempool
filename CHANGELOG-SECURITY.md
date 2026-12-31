# Modifications locales — 1.0.4+security.1

Cette édition dérive de damanic/ha-integration-mempool 1.0.3, commit dabd9e0c5101437dd534bed6f8042ab5364da23b. Elle est publiée par JyMinet dans un fork indépendant ; ce n'est pas une release de l'auteur initial. La licence MIT est conservée.

- Erreurs sans URL, corps distant ni identifiants ; refus des identifiants, paramètres et fragments dans les URL.
- HTTPS par défaut ; HTTP exige un choix explicite. Redirections bloquées.
- Délai de dix secondes par requête et de vingt-cinq secondes par famille ; limites de taille des réponses, lecture en flux, refus des corps compressés pour appliquer la limite sans décompression implicite.
- Validation des réponses, des nombres finis et de leurs bornes, du hash de bloc, des textes et des devises conservées.
- Disponibilité indépendante des sept familles de données ; une panne des prix ne coupe plus les frais. Horodatage `last_success` et rejet des valeurs anciennes.
- Prise en compte de `Retry-After`, y compris les dates HTTP ; temporisation progressive en son absence ; pause partagée par origine et conservée lors d'un rechargement dans la même exécution HA. Les délais sont bornés entre une seconde et un jour.
- Reconfiguration de l'URL et de la cadence, identifiant d'instance tenant compte du protocole, du port et du chemin, migration préservant les identifiants d'entité.
- Seuls les groupes ayant des capteurs actifs sont interrogés après le premier chargement.
- Traductions française/anglaise et diagnostics sans identité de connexion.
- Exemple de calcul corrigé : identifiants, disponibilité, fraîcheur et arrondi.
- Actions GitHub figées sur des commits, tag de release transmis comme donnée, construction déterministe de l'archive et tests automatisés.

Les anciennes connexions HTTP ne sont pas autorisées silencieusement : après mise à jour, utilisez Reconfigurer pour confirmer HTTP ou passer à HTTPS. Les URL contenant des identifiants doivent être remplacées.
