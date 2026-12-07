# Instructions
- Always provide high-level, crisp summaries of code in 1 to 5 lines. Do not explain in detail unless explicitly requested.

## Coding Standards
- **File Size:** Keep files under 500 lines; split large modules into focused, single-responsibility files.
- **Functions & Nesting:** Keep functions small (under ~50 lines) with shallow nesting and early returns.
- **Typing & Docstrings:** Use Python type hints on all function signatures and add concise docstrings for new functions/classes.
- **No Duplication:** Reuse existing helpers/clients (e.g., `redis_client`, `settings`) instead of duplicating logic.
- **Error Handling:** Handle errors explicitly with structured logging; never swallow exceptions silently.

## Project & RAG Rules
- **RAG & Security Guardrails:** Never bypass LLM Guard (`/scan/injection`, `/scan/pii`) or `StreamRestitutor` PII restoration, and never log raw PII.
- **Database & Migrations:** Always create an Alembic migration for any schema/model change—never alter tables manually.
- **Cloud Parity:** Keep `charts/rag-platform` and `infra/terraform/` in sync with any new env vars, ports, or services; never hardcode `localhost` URLs.
- **Verification:** Run `pytest tests/unit tests/integration` after code edits, and `python tests/eval_rag.py` after any retrieval or prompt changes.
