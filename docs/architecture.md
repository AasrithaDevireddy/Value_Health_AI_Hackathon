# Architecture

Browser dashboard -> FastAPI -> Pydantic validation -> receipt extraction or claim form -> deterministic policy engine + lexical policy retrieval -> SQLite persistence -> decisions and audit log. The database performs duplicate lookups and daily meal aggregation. The UI displays the saved decision and rule citation.

No generative LLM is used in the current implementation. This avoids allowing an LLM to invent financial decisions, but it means this is a policy-rules prototype rather than a complete semantic RAG system.
