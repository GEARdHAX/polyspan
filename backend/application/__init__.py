"""Application layer: the use cases the desktop app (and tests) call.

Everything that touches Google, the sheet or the sending engine goes through `services/` unchanged; this package only
composes it. Each public function takes an `AppContext` (where the files are, which settings apply) and plain data,
and returns plain data (dicts and lists that can be sent as JSON).
"""
