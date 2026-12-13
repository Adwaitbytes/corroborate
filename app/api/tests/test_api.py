import json
from dataclasses import replace

from fastapi.testclient import TestClient

from corroborate_api.main import create_app
from corroborate_api.settings import Settings
from corroborate_api.wiring import Services
from tests.fakes import FakeReader, FakeRetriever, sample_evidence

CLAIM = "Is lymphocyst formation lower with retroperitoneal drainage vs no drainage?"


def client(settings: Settings, retriever: FakeRetriever | None = None) -> TestClient:
    services = Services(
        retriever=retriever or FakeRetriever(sample_evidence()), reader=FakeReader(), parity=None
    )
    return TestClient(create_app(settings, services))


def test_check_returns_verdict_with_provenance(settings: Settings) -> None:
    response = client(settings).post("/api/check", json={"claim": CLAIM})
    assert response.status_code == 200
    body = response.json()
    assert body["verdict"] == "lower"
    assert body["abstained"] is False
    assert [s["id"] for s in body["studies"]] == ["S1", "S2"]
    first = body["studies"][0]
    assert first["date"] == "1997-06-01"
    assert first["quote"] in sample_evidence()[1].chunk.text
    assert first["path"][0] == {"kind": "intervention", "label": "retroperitoneal drainage"}
    assert body["tally"]["by_effect"]["lower"] == 1
    assert body["retriever"] == "fake"
    assert body["latency_ms"] >= 0
    assert response.headers["x-content-type-options"] == "nosniff"


def test_check_with_as_of_abstains_when_no_study_is_old_enough(settings: Settings) -> None:
    body = client(settings).post("/api/check", json={"claim": CLAIM, "as_of": "1990-01-01"}).json()
    assert body["abstained"] is True
    assert body["verdict"] == "insufficient data"
    assert body["studies"] == []
    assert body["as_of"] == "1990-01-01"


def test_check_validates_input(settings: Settings) -> None:
    c = client(settings)
    for payload in (
        {"claim": "short"},
        {"claim": "x" * 501},
        {"claim": CLAIM, "as_of": "2999-01-01"},
        {"claim": CLAIM, "extra": 1},
        {"claim": "bad \x00 control characters here"},
        {},
    ):
        response = c.post("/api/check", json=payload)
        assert response.status_code == 422, payload
        assert response.json()["error"] == "invalid_request"


def test_check_normalizes_whitespace(settings: Settings) -> None:
    retriever = FakeRetriever(sample_evidence())
    client(settings, retriever).post("/api/check", json={"claim": f"  {CLAIM}\n\n  "})
    assert retriever.seen[0].question == CLAIM


def test_upstream_failure_is_502_without_internals(settings: Settings) -> None:
    response = client(settings, FakeRetriever((), fail=True)).post(
        "/api/check", json={"claim": CLAIM}
    )
    assert response.status_code == 502
    assert "store down" not in response.text
    assert response.json()["error"] == "upstream_failed"


def test_rate_limit_returns_429_with_retry_after(settings: Settings) -> None:
    c = client(replace(settings, rate_limit=2))
    codes = [c.post("/api/check", json={"claim": CLAIM}).status_code for _ in range(3)]
    assert codes == [200, 200, 429]
    limited = c.post("/api/check", json={"claim": CLAIM})
    assert int(limited.headers["retry-after"]) >= 1


def test_cors_allows_only_configured_origin(settings: Settings) -> None:
    c = client(settings)
    preflight = {"Access-Control-Request-Method": "POST"}
    ok = c.options("/api/check", headers={"Origin": "http://localhost:3000", **preflight})
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:3000"
    bad = c.options("/api/check", headers={"Origin": "https://evil.example", **preflight})
    assert "access-control-allow-origin" not in bad.headers


def test_health_and_degraded_mode(settings: Settings) -> None:
    assert client(settings).get("/api/health").json() == {
        "status": "ok",
        "retriever": "fake",
        "reader": True,
        "parity": False,
    }
    degraded = TestClient(create_app(settings, Services(None, None, None)))
    assert degraded.get("/api/health").json()["status"] == "degraded"
    unavailable = degraded.post("/api/check", json={"claim": CLAIM})
    assert unavailable.status_code == 503
    assert degraded.get("/api/parity").status_code == 503


def test_api_docs_are_not_exposed(settings: Settings) -> None:
    c = client(settings)
    assert c.get("/docs").status_code == 404
    assert c.get("/openapi.json").status_code == 404


def test_responses_serialize_to_json(settings: Settings) -> None:
    body = client(settings).post("/api/check", json={"claim": CLAIM}).json()
    assert json.loads(json.dumps(body)) == body
