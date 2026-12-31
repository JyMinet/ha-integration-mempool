# Installer Mempool corrigé dans Home Assistant

Édition locale **1.0.4+security.1**, issue de la version 1.0.3 auditée. Cette édition n'a pas été publiée par l'auteur initial. Le domaine reste `mempool` afin de conserver la configuration et les identifiants des capteurs existants.

## Installer ou remplacer l'intégration

1. Sauvegarde ta configuration Home Assistant et, si elle existe, une copie du dossier `custom_components/mempool`.
2. Arrête Home Assistant. Décompresse **mempool-1.0.4-security.1-install.zip** dans son dossier de configuration, généralement `/config`. Remplace l'ancien dossier `custom_components/mempool` par celui fourni.
3. Vérifie que le manifeste se trouve exactement ici : `/config/custom_components/mempool/manifest.json`. Il ne doit pas y avoir de second dossier `custom_components` imbriqué.
4. Redémarre Home Assistant.
5. Si Mempool est déjà configuré, conserve son entrée dans **Paramètres → Appareils et services** : la migration se fait au chargement. Pour une première installation, choisis **Ajouter une intégration → Mempool**.

Le ZIP contient uniquement le dossier `custom_components/mempool` et ses fichiers d'exécution, traductions, images et licence. Il ne contient pas les tests. Ce n'est pas une sauvegarde à restaurer depuis l'écran de restauration de Home Assistant, ni une archive à téléverser directement dans HACS.

## Paramètres de connexion

L'URL par défaut est `https://mempool.space`. Pour ton propre serveur, indique son URL finale ; les redirections ne sont plus suivies. Les chemins de base et ports différents sont pris en charge.

Dans le menu de l'entrée Mempool, **Reconfigurer** permet de changer l'URL et l'intervalle de collecte, de 60 à 3600 secondes, avec 300 secondes par défaut.

Pour une ancienne installation HTTP, le chargement restera en erreur jusqu'à ce que tu ouvres **Reconfigurer** et coches **Autoriser HTTP sans chiffrement**, ou passes à HTTPS. La vérification des certificats HTTPS reste active. Les URL contenant un nom d'utilisateur/mot de passe, des paramètres ou un fragment sont refusées.

Une panne des prix ou d'une API minière rend seulement les capteurs concernés indisponibles. L'attribut `last_success` donne la date de la dernière collecte réussie. Les diagnostics de l'intégration ne contiennent ni URL de connexion, ni réponse brute, ni texte d'exception distant.

## Après le redémarrage

- Vérifie les capteurs du périphérique Mempool et les journaux de l'intégration.
- Sur une nouvelle installation en français, les noms et identifiants générés peuvent être traduits ; adapte tes modèles à leur identifiant réel. Les identifiants déjà enregistrés sont conservés.
- Si HACS/Marketplace gère ce dépôt, désactive son remplacement automatique pour conserver ces modifications locales. Une mise à jour amont peut réinstaller le code d'origine.
- Pour revenir en arrière, restaure le dossier sauvegardé puis redémarre. Si tu reviens au code amont 1.0.3 après la migration de configuration, restaure aussi la sauvegarde de configuration correspondante : cette ancienne version ne connaît pas le schéma version 2.

## Modifications et vérifications

Les correctifs portent sur les secrets dans les erreurs, les limites réseau, les schémas de réponse, les pannes partielles, `Retry-After`, la configuration et la migration. Ils incluent aussi les traductions, diagnostics et l'exemple de calcul corrigé. Les sources complètes, tests et workflows renforcés sont fournis dans l'archive de sources séparée.

La version minimale annoncée reste **Home Assistant 2024.12.0**. La suite de tests a été exécutée sur cette version ; le ZIP a aussi été chargé dans un Home Assistant **2026.12.0** temporaire. Les tests de cycle de vie utilisent des réponses API simulées ; le transport HTTP est testé avec de vrais serveurs locaux. Un contrôle distinct en lecture a réussi sur les API publiques de mempool.space.

Les résultats exacts sont fournis dans `VALIDATION-mempool-corrige.md`. Ton installation personnelle n'a pas été modifiée ni testée à distance.
