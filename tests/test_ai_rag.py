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
