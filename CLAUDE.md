# Beachhead Forum Archive

Read-only archive of the Beachhead Online forum (2003-2008), served as a static site with DuckDB-Wasm.

## Architecture

- `scripts/convert.py` — PEP 723 script (run with `uv run`) that parses MySQL dump → DuckDB
- `src/index.html` — Unencrypted SPA source (gitignored)
- `docs/index.html` — StatiCrypt-encrypted version served by GitHub Pages
- `docs/data/beachhead.duckdb` — Single DuckDB file, loaded client-side via DuckDB-Wasm
- `docs/data/uploads/` — Avatars and post attachments

## Commands

- Convert: `uv run scripts/convert.py`
- Verify: `uv run scripts/verify.py`
- Encrypt: `./encrypt.sh` (requires password via prompt or `STATICRYPT_PASSWORD` env var)
- Local test: `python3 -m http.server -d docs 8080`

## Privacy

Excluded: `ibf_messages` (PMs), admin/mod logs, sessions, search results.
Stripped: `password`, `email`, `ip_address`, `validate_key`, `new_pass` from members; `ip_address` from posts; `password` from forums.
