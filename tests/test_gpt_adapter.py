import importlib

from services.model import gpt_adapter as gpt_adapter_module


def reload_adapter(monkeypatch, **env):
    for key in [
        "GPT_MODEL",
        "GPT_OPENAI_BASE_URL",
        "GPT_API_KEY",
        "GPT_AUTH_HEADER",
        "GPT_AUTH_SCHEME",
        "GPT_MAX_TOKENS",
        "GPT_MAX_TOKENS_KEY",
        "GPT_TIMEOUT_SECONDS",
        "GPT_PROBE_TIMEOUT_SECONDS",
        "GPT_PROBE_CACHE_SECONDS",
        "GPT_PROBE_MAX_TOKENS",
        "REQUIRE_GPT",
        "GPT_RESPONSE_FORMAT",
        "GPT_TEMPERATURE",
        "GPT_CHAT_COMPLETIONS_PATH",
    ]:
        monkeypatch.delenv(key, raising=False)
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    return importlib.reload(gpt_adapter_module)


def test_package_import_works():
    assert callable(gpt_adapter_module.process_chore_input)


def test_azure_api_key_defaults(monkeypatch):
    adapter = reload_adapter(monkeypatch)

    assert adapter.AUTH_HEADER == "api-key"
    assert adapter.AUTH_SCHEME == "none"


def test_base_url_without_api_key_is_not_configured_by_default(monkeypatch):
    adapter = reload_adapter(
        monkeypatch,
        GPT_OPENAI_BASE_URL="https://example.openai.azure.com/openai/v1",
    )

    assert adapter.is_gpt_configured() is False


def test_auth_can_be_explicitly_disabled(monkeypatch):
    adapter = reload_adapter(
        monkeypatch,
        GPT_OPENAI_BASE_URL="https://example.openai.azure.com/openai/v1",
        GPT_AUTH_HEADER="none",
        GPT_AUTH_SCHEME="none",
    )

    assert adapter.is_gpt_configured() is True


def test_probe_gpt_connection_uses_chat_endpoint(monkeypatch):
    adapter = reload_adapter(
        monkeypatch,
        GPT_OPENAI_BASE_URL="https://example.openai.azure.com/openai/v1",
        GPT_API_KEY="secret",
    )

    monkeypatch.setattr(adapter, "_open_json", lambda request, timeout=0: {"choices": [{"message": {"content": "ready"}}]})

    result = adapter.probe_gpt_connection(force=True)

    assert result == {
        "ok": True,
        "endpoint": "https://example.openai.azure.com/openai/v1/chat/completions",
        "model": "gpt-5-nano",
    }


def test_probe_gpt_connection_rejects_invalid_shape(monkeypatch):
    adapter = reload_adapter(
        monkeypatch,
        GPT_OPENAI_BASE_URL="https://example.openai.azure.com/openai/v1",
        GPT_API_KEY="secret",
    )

    monkeypatch.setattr(adapter, "_open_json", lambda request, timeout=0: {"status": "ok"})

    try:
        adapter.probe_gpt_connection(force=True)
    except RuntimeError as exc:
        assert str(exc) == "GPT probe returned an unexpected response shape."
    else:
        raise AssertionError("Expected the GPT probe to reject an invalid response.")
