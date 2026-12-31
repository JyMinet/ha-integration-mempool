# Validation de Mempool 1.0.4+security.1

Édition locale dérivée du commit amont `dabd9e0c5101437dd534bed6f8042ab5364da23b` (1.0.3). Les résultats ci-dessous concernent la validation locale avant publication du fork. L'installation personnelle Home Assistant est une étape distincte.

## Résultats

| Vérification | Résultat et périmètre |
|---|---|
| Suite complète sur Home Assistant 2024.12.0, Python 3.13.18, aiohttp 3.11.9 | **54 tests réussis** |
| Chargement du ZIP dans Home Assistant 2026.12.0, Python 3.14.7 | **7 contrôles réussis** dans un runtime temporaire réel |
| API publique mempool.space, appels en lecture avec le client corrigé | **8 familles vérifiées** : backend, frais, mempool, bloc, difficulté, hashrate, récompenses, prix |
| Ruff 0.17.0 | Analyse et formatage validés |
| Construction du ZIP | Structure d'installation, licence, version, exclusions et reproductibilité testées |

La suite complète couvre les URL et données mal formées, les nombres non finis, les limites de réponse avec et sans `Content-Length`, les corps compressés, les redirections, les délais réseau, le repli 404 des frais, les erreurs 503, `Retry-After`, les pauses partagées entre clients, les flux de configuration, les doublons, la migration, les pannes partielles et totales, la reprise, la fraîcheur, les noms français, les diagnostics, le modèle Jinja et la création des archives, dont la correspondance exacte du ZIP HACS avec le ZIP manuel.

Les contrôles sur Home Assistant 2026.12.0 chargent le contenu du ZIP dans un nouveau dossier temporaire : démarrage du cœur HA, configuration et 18 capteurs réels, panne des prix isolée, reprise, reconfiguration avec conservation des identifiants, diagnostics sans URL et déchargement sans écouteurs résiduels. Ce script n'utilise pas les fixtures d'une autre version de Home Assistant.

Les réponses distantes sont simulées dans les tests de cycle de vie HA. Les tests de transport utilisent de vrais serveurs HTTP limités à la boucle locale. Le contrôle distinct sur mempool.space vérifie la compatibilité des réponses réelles, sans test de charge et sans authentification.

## Reproduire les vérifications

Dans des environnements séparés, à partir de l'archive de sources :

```sh
# Minimum annoncé, avec Python 3.13
python -m pip install -r requirements-test-min.txt
python -m pytest

# Analyse statique
python -m pip install -r requirements.txt
python -m ruff check .
python -m ruff format . --check

# Runtime récent, avec Python 3.14 dans un autre environnement
python -m pip install homeassistant==2026.12.0
python scripts/build_release.py --output dist/install.zip
python scripts/smoke_runtime.py dist/install.zip
```

`requirements-test.txt` fournit aussi un environnement cohérent avec les fixtures de Home Assistant 2026.10.4 ; une première série de 51 tests y a réussi avant les deux derniers tests de modèle et de langue française. La matrice CI fournie prévoit les deux environnements de fixtures et le contrôle de runtime récent. Cette CI n'a pas été lancée sur GitHub.

## Limites

Ces contrôles ne sont pas un test de ton installation, de toutes les versions intermédiaires de HA ou de tous les déploiements Mempool auto-hébergés. Ils ne constituent pas une certification de sécurité. Les versions et dépendances de test ne sont pas incluses dans le ZIP d'installation : Home Assistant fournit ses bibliothèques habituelles.

Les empreintes finales des archives sont consignées dans `SHA256SUMS-mempool-corrige.txt`. Elles permettent de contrôler les téléchargements ; elles ne sont pas une signature de l'auteur amont.
