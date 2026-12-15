# AI Usage Disclosure

## 1. AI tools and assisted tasks

The following tools were used during development and review of ClaimWise:

### ChatGPT (OpenAI)
Used as a development assistant for:
- Discussing the application architecture and implementation approach.
- Drafting and reviewing code changes.
- Troubleshooting implementation and integration issues.
- Helping prepare test cases and technical documentation.
- Reviewing data-generation, evaluation and prediction logic.
- Explaining errors and suggesting debugging steps.

AI-generated suggestions were reviewed by the team. They were not treated as automatically correct or accepted without checking the relevant code and outputs.

### Other tools and services

- **GitHub Actions:** used to execute automated repository checks and tests. It was used as CI infrastructure, not as a code-generation agent.
- **OpenRouter:** optional LLM inference provider used by the application when configured. It is an application service, not a development agent.
- **OpenAI API:** optional application inference provider when configured.


## 2. Three concrete issues identified during review

### Issue 1 — Keyword retrieval was incorrectly described as semantic RAG

**What went wrong:** An initial description referred to the policy retrieval implementation as semantic RAG. Code inspection showed that the retrieval logic was based on token overlap rather than embedding similarity.

**How the team caught it:** The retrieval implementation was inspected rather than relying on the feature description.

**Correction:** The retrieval implementation was changed to use sentence-transformer embeddings and cosine similarity, with an explicit lexical fallback when embedding retrieval is unavailable.

**What the team learned:** A feature must be described according to the retrieval method actually executed. Runs using `lexical_fallback` must not be represented as embedding-based semantic retrieval.

### Issue 2 — The policy Q&A helper did not use the shared OpenRouter configuration

**What went wrong:** The claim-assessment path used the OpenRouter-compatible client, but the separate `ask_policy` helper instantiated the OpenAI client directly. As a result, an environment configured only with an OpenRouter API key could fail when the user asked a policy question.

**How the team caught it:** The two LLM call paths were reviewed and their provider/client configuration was compared.

**Correction:** The policy Q&A helper was updated to use the shared provider, client and model-selection helpers.

**What the team learned:** Shared provider configuration should be used consistently across all LLM call paths, rather than configuring each feature independently.

### Issue 3 — The committed held-out predictions were stale

**What went wrong:** The committed predictions file did not correspond to the current held-out test split.

**How the team caught it:** The claim IDs and row counts in the predictions file were compared with the current held-out input file.

**Correction:** The prediction script was updated to read `data/claims_test.csv`, generate a prediction for each held-out claim and avoid reading `data/private_test_labels.csv`. The submission-validation script checks exact claim-ID set equality.

**What the team learned:** Prediction files must be regenerated from the final test inputs and validated before submission. Private test labels must not be used for tuning or prediction generation.

## 3. Team Contributions and Human Review

The project was developed collaboratively by **Aasritha Sai** and **Dhanya Sri**, with the majority of the implementation, integration, debugging and documentation work carried out by Aasritha Sai.

**Aasritha Sai**
- Led the overall implementation and integration of the ClaimWise application.
- Worked on the receipt-processing workflow, claim validation and deterministic policy decision logic.
- Implemented data pipeline and application functionality.
- Worked on the RAG and optional LLM integration.
- Handled evaluation, prediction generation, testing, debugging and submission documentation.

**Dhanya Sri**
- Contributed to the collaborative development and review of the project.
- Implemented and integrated the database operations.
- Participated in reviewing the application and its functionality.
- Supported project discussions, verification and submission preparation.


## 4. Responsible use and verification

- AI assistance was used to support development, debugging and documentation; it does not replace team understanding or review.
- The deterministic policy engine remains responsible for the final claim decision.
- The optional LLM is advisory and must not authorize payment or override deterministic policy controls.
- Synthetic data is used for development and evaluation. Private held-out labels must not be committed or used to tune the system.
- Reported test results, metrics and database validation claims must be supported by actual execution outputs.
- The team is responsible for verifying the final code, documentation, generated predictions and submission contents.