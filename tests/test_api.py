import os

from fastapi.testclient import TestClient

for key in [
    "GPT_OPENAI_BASE_URL",
    "GPT_API_KEY",
    "GPT_AUTH_HEADER",
    "GPT_AUTH_SCHEME",
    "REQUIRE_GPT",
]:
    os.environ.pop(key, None)

from services.api import app as app_module


client = TestClient(app_module.app)


def test_readyz_reports_local_state():
    response = client.get("/readyz")

    assert response.status_code == 200
    assert response.json() == {
        "ok": True,
        "gptConfigured": False,
        "gptRequired": False,
        "gptReachable": None,
        "webMounted": True,
    }


def test_readyz_rejects_missing_required_gpt(monkeypatch):
    monkeypatch.setattr(app_module, "is_gpt_required", lambda: True)
    monkeypatch.setattr(app_module, "is_gpt_configured", lambda: False)

    response = client.get("/readyz")

    assert response.status_code == 503
    assert response.json()["detail"] == "GPT endpoint is required but not configured."


def test_readyz_deep_probe_marks_gpt_reachable(monkeypatch):
    monkeypatch.setattr(app_module, "is_gpt_required", lambda: True)
    monkeypatch.setattr(app_module, "is_gpt_configured", lambda: True)
    monkeypatch.setattr(app_module, "probe_gpt_connection", lambda: {"ok": True})

    response = client.get("/readyz?deep=1")

    assert response.status_code == 200
    assert response.json()["gptReachable"] is True


def test_readyz_deep_probe_degrades_when_gpt_is_optional(monkeypatch):
    monkeypatch.setattr(app_module, "is_gpt_required", lambda: False)
    monkeypatch.setattr(app_module, "is_gpt_configured", lambda: True)

    def fail_probe():
        raise RuntimeError("401 unauthorized")

    monkeypatch.setattr(app_module, "probe_gpt_connection", fail_probe)

    response = client.get("/readyz?deep=1")

    assert response.status_code == 200
    assert response.json()["gptReachable"] is False


def test_process_route_returns_cards():
    response = client.post(
        "/api/process",
        json={
            "id": "input-1",
            "type": "mixed",
            "text": "clean the kitchen before guests arrive and buy detergent",
            "imageDataUrls": ["data:image/png;base64,abc"],
            "source": "web",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["clarification"] is None
    assert len(payload["cards"]) == 2
    assert {card["actionType"] for card in payload["cards"]} == {"reminder", "shopping"}
