# ClaimWise AI / RAG architecture

## Retrieval
- Policy rules R1–R7 are stored as text chunks with stable rule IDs.
- `sentence-transformers/all-MiniLM-L6-v2` creates normalized dense embeddings.
- Query and policy vectors are compared using cosine similarity.
- Top-k retrieved passages are returned with similarity scores and rule IDs.
- If model weights cannot be loaded (for example, offline CI), the service reports `lexical_fallback`; that run must not be represented as semantic vector retrieval.

## Generation
- When `OPENROUTER_API_KEY` is configured, the app uses OpenRouter’s OpenAI-compatible API and `openrouter/free` router by default. Alternatively, when `OPENAI_API_KEY` is configured, `gpt-4.1-mini` (configurable through `OPENAI_MODEL`) receives the claim, retrieved policy passages and deterministic result.
- The model returns structured advisory JSON with an advisory decision, explanation, cited rules and missing information.
- A separate policy Q&A endpoint uses the same retrieval pipeline and produces grounded natural-language answers.

## Safety boundary
The LLM does not authorize payment and cannot override deterministic controls. Python/SQL remains authoritative for hard limits, missing evidence, duplicate detection and final decision. LLM citations are filtered to IDs among the retrieved passages. Treat model output as advisory and review it.

## Configuration
Copy `.env.example` to `.env`, set `OPENROUTER_API_KEY` for free model routing, or `OPENAI_API_KEY` for OpenAI, and optionally configure `OPENAI_MODEL` and `RAG_EMBEDDING_MODEL`. Never commit `.env`. The first embedding-model load may require internet access to download model weights.
