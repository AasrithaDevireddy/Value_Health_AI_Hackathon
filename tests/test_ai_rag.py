from app import ai
from app.ai import retrieve_policy_semantic, assess_with_llm

def test_policy_retrieval_returns_ranked_policy_passages():
    results = retrieve_policy_semantic("hotel nightly rate and manager prior approval", top_k=3)
    assert len(results) == 3
    assert results[0]["id"] == "R3"
    assert all("text" in item and "retrieval_mode" in item for item in results)

def test_llm_is_explicitly_optional_when_api_key_missing(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    result = assess_with_llm(
        {"category":"MEAL"}, [{"id":"R1","text":"Meals capped at INR 800"}],
        "APPROVE", "Within cap"
    )
    assert result["enabled"] is False
    assert result["status"] == "not_configured"

def test_policy_assistant_uses_configured_openrouter_client(monkeypatch):
    class Completions:
        def create(self, **kwargs):
            assert kwargs["model"] == "openrouter/test-model"
            return type("Response", (), {
                "choices": [type("Choice", (), {
                    "message": type("Message", (), {"content": "Use rule R1."})()
                })()]
            })()

    client = type("Client", (), {"chat": type("Chat", (), {"completions": Completions()})()})()
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.setattr(ai, "_llm_client", lambda: client)
    monkeypatch.setattr(ai, "_llm_model", lambda: "openrouter/test-model")
    monkeypatch.setattr(ai, "retrieve_policy_semantic", lambda question, top_k: [{"id": "R1", "text": "Meal cap"}])

    result = ai.ask_policy("What is the meal cap?")
    assert result["answer"] == "Use rule R1."
    assert result["llm_enabled"] is True
