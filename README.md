# Mempool Security — Home Assistant / HACS

Version **1.0.4+security.1**, derived from [damanic/ha-integration-mempool 1.0.3](https://github.com/damanic/ha-integration-mempool/releases/tag/1.0.3). This fork is maintained at [JyMinet/ha-integration-mempool](https://github.com/JyMinet/ha-integration-mempool) and is distributed through HACS as a custom repository. It is not a release from the upstream author. The MIT license and original attribution are retained.

The integration exposes 18 Bitcoin network sensors: fee estimates, mempool statistics, block height, difficulty, network hashrate, mining rewards, last block's mining pool, and BTC prices. It never uses wallet keys or signs transactions.

## Installation avec HACS

[Ouvrir ce dépôt dans HACS](https://my.home-assistant.io/redirect/hacs_repository/?owner=JyMinet&repository=ha-integration-mempool&category=integration)

1. Dans HACS, ouvre **⋮ → Dépôts personnalisés**.
2. Ajoute `https://github.com/JyMinet/ha-integration-mempool`, catégorie **Intégration**.
3. Ouvre **Mempool Security (JyMinet)** et télécharge la dernière version.
4. Redémarre Home Assistant après le téléchargement.

À partir de HA 2026.11, utilise **Paramètres → Marketplace → Ajouter depuis un lien** pour ajouter le même dépôt.

Pour une mise à jour, conserve l'entrée **Mempool** dans **Appareils et services** : le domaine reste `mempool`, et la migration préserve les identifiants enregistrés. Une installation HTTP doit être confirmée dans **Reconfigurer** après migration. Sauvegarde Home Assistant avant le remplacement. Si HACS signale un conflit avec le dépôt amont déjà installé, n'ajoute pas une deuxième entrée Mempool et conserve la configuration HA pendant le changement de dépôt.

La release fournit `mempool.zip` pour HACS, avec les fichiers du composant à la racine. L'archive `mempool-install.zip` est destinée à la copie manuelle dans le dossier de configuration.

## Manual installation or upgrade

1. Back up your Home Assistant configuration and the existing `custom_components/mempool` directory.
2. Stop Home Assistant and replace that directory with the one from the installation ZIP. Extract the ZIP into the Home Assistant configuration directory: the result must be `config/custom_components/mempool/manifest.json`.
3. Restart Home Assistant. For an upgrade, keep the existing integration entry in Devices & Services so entity IDs are retained.
4. For a first installation, add **Mempool** under Settings → Devices & Services. The default instance is `https://mempool.space`.

This ZIP is a manual installation archive, not a file to import into Home Assistant's backup restoration screen. Use this fork as the managed HACS/Marketplace repository to retain the security changes; the upstream repository ships different code.

## Connection settings

Use the entry's **Reconfigure** action to change its base URL or polling interval (60–3600 seconds; default 300). The URL may include a base path and a non-default port. Credentials, query strings and fragments are rejected. Redirects are blocked: configure the final instance URL directly.

HTTPS certificate validation remains enabled. HTTP requires the explicit **Allow unencrypted HTTP** option. Existing HTTP entries become unavailable until reconfigured with that consent or moved to HTTPS; their entry and entity IDs are retained.

An instance must provide valid Mempool `backend-info` data for setup. Optional statistics endpoints may fail independently after that: a price or mining endpoint outage does not disable fee or mempool sensors. A missing pool name only affects the last-miner sensor.

## Freshness and resource limits

Each sensor exposes a `last_success` timestamp for its metric group. A failed group becomes unavailable without publishing its old values as new. Values older than twice the configured interval, with a minimum of ten minutes, are rejected on evaluation. Automations can also inspect `last_success` explicitly.

Requests have a ten-second total timeout; a complete metric group has a twenty-five-second budget. Response limits are 8 KiB for backend/fees, 128 bytes for the block hash, 16 KiB for prices, and 512 KiB for other endpoints. The client requests uncompressed bodies and rejects compressed responses so the size cap does not require unbounded decompression. Normal mempool.space responses were checked with this policy.

HTTP 429 pauses requests to the same origin. `Retry-After` seconds and HTTP dates are supported, bounded from one second to one day. Without a usable header, delays grow from five minutes to one hour. The quiet period survives entry reloads while Home Assistant stays running. It is not persisted across a full process restart.

After initial setup, only groups with active sensor listeners are polled. The default fully enabled configuration normally uses eight requests per cycle; fee fallback may add one request to the first cycle on old instances. Runtime dependencies remain supplied by Home Assistant; the manifest adds no pip packages.

## Diagnostics, translations and example

English and French interface/sensor names are included. Existing entity IDs remain stable; newly created entity IDs follow Home Assistant's server language. Diagnostics expose group availability, timestamps, safe error categories and retry delay without instance URLs or raw responses.

See [CHANGELOG-SECURITY.md](CHANGELOG-SECURITY.md) for the fixes and [mining-breakeven-template.md](mining-breakeven-template.md) for the corrected template. Adapt example entity IDs to your registry, especially on a newly created French-language installation.

## Validation and building

Home Assistant 2024.12.0 remains the declared minimum. See `VALIDATION.md` for the actual verification results and scope. No claim is made that every intermediate HA version or self-hosted Mempool version has been tested.

```sh
python3 -m pip install -r requirements.txt -r requirements-test.txt
python3 -m ruff check .
python3 -m ruff format . --check
python3 -m pytest
python3 scripts/build_release.py --output dist/mempool-install.zip
```

Use Python 3.14 for the normal test dependencies. For the minimum-version test environment, use Python 3.13 and `requirements-test-min.txt`. Both test dependency files pin the Home Assistant fixture release and its corresponding HA version. The standalone runtime test uses an installation with `homeassistant==2026.12.0` and no fixture package:

```sh
python3 scripts/smoke_runtime.py dist/mempool-install.zip
```

For an upstream-style HACS release asset instead of the manual installation layout:

```sh
python3 scripts/build_release.py --layout component --output dist/mempool.zip
```

The builder validates release versions and excludes tests, caches and compiled files. It includes the MIT license and produces deterministic ZIP entries. Nothing is published by these commands.
