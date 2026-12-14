import io

from backend.app.core.config import settings
from backend.app.services.document_service import BM25, tokenize
from backend.app.services.m365_agent import get_agent_client

HLD = b"""# Overview
The Ordering Service validates customer, price and stock.

## Payment failure handling
When the payment gateway declines a charge the order moves to PAYMENT_PENDING.
The service retries three times with exponential backoff.
"""


def upload(client, name="Ordering_Service_HLD_v2.1.md", data=HLD, **params):
    return client.post("/api/documents/upload", params=params, files={"file": (name, io.BytesIO(data))})


def test_bm25_positive_on_tiny_corpus():
    idx = BM25([tokenize("payment retry backoff"), tokenize("gateway tokens")])
    scores = idx.get_scores(tokenize("payment?"))
    assert scores[0] > 0 and scores[1] == 0


def test_health_is_public(client):
    r = client.get("/api/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_upload_search_and_metadata(client):
    r = upload(client)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["chunk_count"] >= 2 and d["version"] == "2.1" and d["component"] == "ordering"
    hits = client.get("/api/search", params={"q": "How are payment failures retried?"}).json()
    assert hits["total_hits"] > 0
    assert hits["hits"][0]["filename"] == "Ordering_Service_HLD_v2.1.md"


def test_duplicate_upload_detected(client):
    r = upload(client, name="Copy_of_ordering.md")
    assert r.json()["duplicate"] is True


def test_rejects_bad_type_and_sanitises_path(client):
    assert upload(client, name="evil.exe", data=b"x").status_code == 400
    r = upload(client, name="../../etc/passwd_HLD_v9.md", data=b"# T\nsecurity notes for the gateway")
    assert r.status_code == 200
    assert "/" not in r.json()["filename"] and ".." not in r.json()["filename"]


def test_size_limit(client, monkeypatch):
    monkeypatch.setattr(settings, "max_upload_mb", 0)
    assert upload(client, name="big_v1.md", data=b"hello world").status_code == 413


def test_chat_not_configured(client, monkeypatch):
    monkeypatch.setattr(get_agent_client(), "secret", "")
    r = client.post("/api/chat", json={"question": "anything"}).json()
    assert r["success"] is False and "M365_DIRECT_LINE_SECRET" in r["answer"]


def test_chat_full_flow_injects_local_context(client, fake_agent):
    r = client.post("/api/chat", json={"question": "payment failure retries?"}).json()
    assert r["success"] and r["latency_ms"] == 123
    assert r["local_hits"], "local hits returned to the UI"
    assert "Local knowledge base context" in fake_agent[0] and "payment failure retries?" in fake_agent[0]
    assert "Payment_HLD_v1.0.md" in r["sources"] and "Ordering_Service_HLD_v2.1.md" in r["sources"]
    assert client.get("/api/stats").json()["queries"] >= 1


def test_chat_without_local_context(client, fake_agent):
    client.post("/api/chat", json={"question": "payment failure retries?", "include_local_context": False})
    assert fake_agent[0] == "payment failure retries?"


def test_api_key_enforced(client, monkeypatch):
    monkeypatch.setattr(settings, "api_key", "s3cret")
    assert client.get("/api/stats").status_code == 401
    assert client.get("/api/stats", headers={"X-API-Key": "s3cret"}).status_code == 200
    assert client.get("/api/health").status_code == 200


def test_delete_document(client):
    docs = client.get("/api/documents").json()["items"]
    target = next(d for d in docs if d["filename"].startswith("passwd"))
    assert client.delete(f"/api/documents/{target['doc_id']}").status_code == 200
    assert client.get(f"/api/documents/{target['doc_id']}").status_code == 404


def test_static_traversal_blocked(client):
    assert client.get("/static/..%2f..%2fbackend%2fapp%2fmain.py").status_code == 404
    assert client.get("/").status_code == 200
