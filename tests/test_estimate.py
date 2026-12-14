import math

from backend.app.services.estimator import compute_estimate, is_estimation_question, parse_estimate
from backend.app.services.m365_agent import get_agent_client

REPLY = """**Summary** Adds a new payment method.
**Impacted components** - Payment_HLD_v1.0.md, Gateway section

```json
ESTIMATE_JSON: {"items":[
 {"task":"Design","role":"Architect","optimistic":1,"likely":2,"pessimistic":3},
 {"task":"Build adapter","role":"Developer","optimistic":2,"likely":3,"pessimistic":8},
 {"task":"Broken","role":"QA","optimistic":"x"}],
 "confidence":"Medium"}
```"""


def test_intent_detection():
    assert is_estimation_question("How much effort to add a payment method?")
    assert is_estimation_question("estimate this change")
    assert not is_estimation_question("How does the gateway authenticate calls?")


def test_pert_math_and_cleanup():
    text, est = parse_estimate(REPLY, team_size=2)
    assert "ESTIMATE_JSON" not in text and "```" not in text and text.endswith("Gateway section")
    assert len(est.items) == 2  # invalid item dropped
    dev = next(i for i in est.items if i.role == "Developer")
    assert dev.expected == 3.67 and dev.std_dev == 1.0  # (2+12+8)/6, (8-2)/6
    assert est.total_expected == 5.67
    assert math.isclose(est.range_high - est.total_expected, math.sqrt(1 + (2 / 6) ** 2), abs_tol=0.02)
    assert est.confidence == "medium" and est.by_role["Architect"] == 2.0
    assert est.elapsed_weeks == round(5.67 / (2 * 5 * 0.7), 1)


def test_unordered_numbers_are_sorted_and_garbage_ignored():
    est = compute_estimate({"items": [{"task": "t", "optimistic": 5, "likely": 1, "pessimistic": 3}]})
    assert (est.items[0].optimistic, est.items[0].likely, est.items[0].pessimistic) == (1, 3, 5)
    assert compute_estimate({"items": [{"task": "t", "optimistic": -1, "likely": 1, "pessimistic": 2}]}) is None
    assert parse_estimate("plain answer, no block")[1] is None
    assert parse_estimate("text ESTIMATE_JSON: {not json")[1] is None


def _patch(monkeypatch, reply):
    seen = []

    async def ask(question, conversation_id=None, user_id="user", **kw):
        seen.append(question)
        return reply, "c", 5

    monkeypatch.setattr(get_agent_client(), "ask", ask)
    return seen


def test_chat_auto_switches_to_estimate(client, monkeypatch):
    seen = _patch(monkeypatch, REPLY)
    r = client.post("/api/chat", json={"question": "How much effort to add Apple Pay?", "team_size": 2}).json()
    assert r["mode"] == "estimate" and r["estimate"]["total_expected"] == 5.67
    assert "ESTIMATE_JSON" in seen[0] and "TASK: How much effort" in seen[0] and "Team size available: 2" in seen[0]
    assert "ESTIMATE_JSON" not in r["answer"]


def test_estimate_endpoint_and_normal_chat_unaffected(client, monkeypatch):
    _patch(monkeypatch, REPLY)
    r = client.post("/api/estimate", json={"task": "Add Apple Pay as a payment option"}).json()
    assert r["mode"] == "estimate" and r["estimate"]["unit"] == "person-days"
    _patch(monkeypatch, "Plain answer from gateway_HLD.md")
    r = client.post("/api/chat", json={"question": "How does the gateway authenticate?"}).json()
    assert r["mode"] == "answer" and r["estimate"] is None
    _patch(monkeypatch, "I could not size this, no JSON")
    r = client.post("/api/chat", json={"question": "estimate this", "mode": "estimate"}).json()
    assert r["success"] and r["estimate"] is None and "could not size" in r["answer"]
