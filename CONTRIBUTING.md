# Development and verification

This tree is a local derivative of damanic/ha-integration-mempool 1.0.3. See CHANGELOG-SECURITY.md and LICENSE. No upstream repository changes or release publication are performed by local tests or builds.

Use a separate virtual environment. Install requirements.txt for linting and requirements-test.txt for the Home Assistant 2026.10.4 fixture environment (Python 3.14), or requirements-test-min.txt for Home Assistant 2024.12.0 (Python 3.13).

Run `python -m ruff check .`, `python -m ruff format . --check` and `python -m pytest`. Tests cover schema rejection, real local HTTP streams, response limits, redirects, timeouts, rate limiting, config flows, migration, reconfiguration, availability, translations, diagnostics, template evaluation and release packaging.

The tests do not contact mempool.space: API endpoint methods are mocked for HA lifecycle tests, and client transport tests use loopback HTTP servers. Bluetooth hardware is not initialized. A session fixture initializes c-ares' process-wide cleanup thread before the older fixture package checks for thread leaks.

For Home Assistant 2026.12.0, use a separate environment with the core package and `scripts/smoke_runtime.py`. This avoids importing a fixture package built for another HA release. The script extracts the ZIP into a temporary directory, bootstraps real HA, and checks configuration, all 18 sensors, partial failure, recovery, reconfiguration, diagnostics and unload. Only remote API methods are mocked.

Build manual installation archives with `scripts/build_release.py`. The `component` layout is reserved for upstream-style HACS assets. CI actions are pinned to full commits and Dependabot remains enabled. Verify dependency updates and run tests before changing the pinned references.
