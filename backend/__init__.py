"""Polyspan campaign engine (new layers, built alongside the legacy `services/` package).

- `domain/`          pure Python objects and rules (no Google, SQLite or UI imports)
- `infrastructure/`  SQLite connection, versioned migrations (and later repositories and workers)

The legacy `services/` code is not modified by this package. Nothing here can send email.
"""
