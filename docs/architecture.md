# Architecture

Browser dashboard -> FastAPI -> Pydantic validation -> receipt extraction or claim form -> deterministic policy engine + RAG/LLM advisory -> selected database backend -> decisions and audit log. The UI displays the saved decision and rule citation.

## Database architecture

`app/db.py` is the compatibility facade used by FastAPI. It selects exactly one backend through `DB_TYPE` and `DATABASE_URL`:

- SQLite remains available through `SQLITE_PATH`.
- PostgreSQL uses Psycopg 3 and `DATABASE_URL`.
- `app/database/sqlite.py` and `app/database/postgresql.py` implement the same operations.
- `schema_sqlite.sql` and `schema_postgresql.sql` are separate compatible schemas.

Claims, decisions and audit records are written in backend transactions. PostgreSQL uses transactional advisory locks for duplicate-bill and employee/day meal-cap validation. Docker Compose selects PostgreSQL 16 by default.

No generative LLM is used in the current implementation. This avoids allowing an LLM to invent financial decisions, but it means this is a policy-rules prototype rather than a complete semantic RAG system.
