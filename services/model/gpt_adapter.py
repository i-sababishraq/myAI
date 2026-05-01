import json
import os
import re
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Set

try:
    from .prompts import CARD_SCHEMA_HINT, SYSTEM_PROMPT
except ImportError:  # pragma: no cover - direct script execution fallback.
    from prompts import CARD_SCHEMA_HINT, SYSTEM_PROMPT


MODEL = os.getenv("GPT_MODEL", "gpt-5-nano")
BASE_URL = os.getenv("GPT_OPENAI_BASE_URL", "").rstrip("/")
API_KEY = os.getenv("GPT_API_KEY", "")
AUTH_HEADER = os.getenv("GPT_AUTH_HEADER", "api-key")
AUTH_SCHEME = os.getenv("GPT_AUTH_SCHEME", "none")
MAX_TOKENS = int(os.getenv("GPT_MAX_TOKENS", "900"))
MAX_TOKENS_KEY = os.getenv(
    "GPT_MAX_TOKENS_KEY",
    "max_completion_tokens" if MODEL.startswith("gpt-5") else "max_tokens",
)
TIMEOUT_SECONDS = int(os.getenv("GPT_TIMEOUT_SECONDS", "60"))
PROBE_TIMEOUT_SECONDS = int(os.getenv("GPT_PROBE_TIMEOUT_SECONDS", "15"))
PROBE_CACHE_SECONDS = int(os.getenv("GPT_PROBE_CACHE_SECONDS", "60"))
PROBE_MAX_TOKENS = int(os.getenv("GPT_PROBE_MAX_TOKENS", "16"))
REQUIRE_GPT = os.getenv("REQUIRE_GPT", "").lower() in {"1", "true", "yes", "on"}
USE_RESPONSE_FORMAT = os.getenv("GPT_RESPONSE_FORMAT", "").lower() in {"1", "true", "yes", "on"}
TEMPERATURE = os.getenv("GPT_TEMPERATURE", "")
_PROBE_CACHE: dict[str, Any] = {
    "checked_at": 0.0,
    "ok": False,
    "result": None,
    "error": None,
}


def get_gpt_model():
    return MODEL


def is_gpt_configured():
    return bool(BASE_URL and (API_KEY or not _auth_enabled()))


def is_gpt_required():
    return REQUIRE_GPT


def process_chore_input(payload):
    if is_gpt_configured():
        try:
            return _call_openai_compatible(payload)
        except Exception as exc:  # pragma: no cover - fallback is intentional for demos.
            if REQUIRE_GPT:
                raise
            print(f"GPT endpoint unavailable, using fallback: {exc}")
    elif REQUIRE_GPT:
        raise RuntimeError("GPT endpoint is required but GPT_OPENAI_BASE_URL/GPT_API_KEY is not configured.")
    return _fallback_agent(payload)


def probe_gpt_connection(force=False):
    if not is_gpt_configured():
        raise RuntimeError("GPT endpoint is not configured.")

    now = time.monotonic()
    if not force and _PROBE_CACHE["checked_at"] and now - _PROBE_CACHE["checked_at"] < PROBE_CACHE_SECONDS:
        if _PROBE_CACHE["ok"]:
            return _PROBE_CACHE["result"]
        raise RuntimeError(_PROBE_CACHE["error"])

    request = urllib.request.Request(
        _chat_endpoint(),
        data=json.dumps({
            "model": MODEL,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT.strip()},
                {"role": "user", "content": "Respond with the single word ready."},
            ],
            MAX_TOKENS_KEY: PROBE_MAX_TOKENS,
        }).encode("utf-8"),
        headers=_request_headers(),
        method="POST",
    )

    try:
        data = _open_json(request, timeout=min(TIMEOUT_SECONDS, PROBE_TIMEOUT_SECONDS))
        if not isinstance(data, dict) or not data.get("choices"):
            raise RuntimeError("GPT probe returned an unexpected response shape.")
        result = {
            "ok": True,
            "endpoint": _chat_endpoint(),
            "model": MODEL,
        }
        _PROBE_CACHE.update({
            "checked_at": now,
            "ok": True,
            "result": result,
            "error": None,
        })
        return result
    except Exception as exc:
        message = str(exc)
        _PROBE_CACHE.update({
            "checked_at": now,
            "ok": False,
            "result": None,
            "error": message,
        })
        raise RuntimeError(message) from exc


def _call_openai_compatible(payload):
    content = [
        {"type": "text", "text": _user_prompt(payload)}
    ]

    for image_ref in (payload.get("imageDataUrls") or payload.get("imageRefs") or []):
        content.append({
            "type": "image_url",
            "image_url": {"url": image_ref},
        })

    body = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": content},
        ],
        MAX_TOKENS_KEY: MAX_TOKENS,
    }
    if TEMPERATURE.strip():
        body["temperature"] = float(TEMPERATURE)
    if USE_RESPONSE_FORMAT:
        body["response_format"] = {"type": "json_object"}

    request = urllib.request.Request(
        _chat_endpoint(),
        data=json.dumps(body).encode("utf-8"),
        headers=_request_headers(),
        method="POST",
    )
    data = _open_json(request)
    content_text = data["choices"][0]["message"]["content"]
    parsed = _parse_model_json(content_text)
    return _validate_response(parsed, payload)


def _request_headers():
    headers = {
        "Content-Type": "application/json",
    }
    if API_KEY and _auth_enabled():
        headers[AUTH_HEADER] = _auth_value()
    return headers


def _auth_enabled():
    return AUTH_HEADER.strip().lower() not in {"", "none", "false"}


def _open_json(request, timeout=TIMEOUT_SECONDS):
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"GPT endpoint returned HTTP {exc.code}: {detail[:600]}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"GPT endpoint connection failed: {exc.reason}") from exc


def _chat_endpoint():
    if BASE_URL.endswith("/chat/completions"):
        return BASE_URL

    path = os.getenv("GPT_CHAT_COMPLETIONS_PATH")
    if path is None:
        path = "/chat/completions" if BASE_URL.endswith("/v1") else "/openai/v1/chat/completions"
    path = path.strip()
    if not path:
        return BASE_URL
    return f"{BASE_URL}/{path.lstrip('/')}"


def _auth_value():
    if AUTH_SCHEME.lower() in {"", "none", "false"}:
        return API_KEY
    return f"{AUTH_SCHEME} {API_KEY}"


def _parse_model_json(content_text):
    text = str(content_text or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?", "", text, flags=re.IGNORECASE).strip()
        text = re.sub(r"```$", "", text).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, flags=re.DOTALL)
        if match:
            return json.loads(match.group(0))
        raise


def _user_prompt(payload):
    text = payload.get("text") or ""
    transcript = payload.get("transcript") or ""
    source = payload.get("source", "web")
    input_type = payload.get("type", "text")
    source_toggles = payload.get("sourceToggles") or {}
    image_refs = payload.get("imageRefs") or []
    image_count = len(payload.get("imageDataUrls") or image_refs)
    return "\n".join([
        CARD_SCHEMA_HINT,
        f"Source app: {source}",
        f"Input type: {input_type}",
        f"Text: {text}",
        f"Transcript: {transcript}",
        f"Image references: {image_refs}",
        f"Image payload count: {image_count}",
        f"Enabled context sources: {source_toggles}",
        "Create no more than four flash cards.",
    ])


def _validate_response(parsed, payload):
    cards = []
    for card in parsed.get("cards", [])[:4]:
        cards.append({
            "title": str(card.get("title") or "Review chore"),
            "reason": str(card.get("reason") or "Generated from your captured context."),
            "actionType": _pick(card.get("actionType"), {"chore", "reminder", "shopping", "email_followup", "note_review"}, "chore"),
            "steps": [str(step) for step in (card.get("steps") or [])][:4] or ["Review", "Complete", "Mark done"],
            "priority": _pick(card.get("priority"), {"low", "medium", "high"}, "medium"),
            "dueAt": card.get("dueAt"),
            "sourceRefs": card.get("sourceRefs") or [_source_ref(payload)],
            "confidence": _bounded_float(card.get("confidence"), 0.0, 1.0, 0.75),
        })
    return {
        "clarification": parsed.get("clarification"),
        "cards": cards or _fallback_agent(payload)["cards"],
    }


def _pick(value, allowed, fallback):
    return value if isinstance(value, str) and value in allowed else fallback


def _bounded_float(value, low, high, fallback):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return fallback
    return max(low, min(high, number))


def _fallback_agent(payload):
    text = " ".join(filter(None, [payload.get("text"), payload.get("transcript")])).strip()
    has_image = payload.get("type") in {"image", "mixed"}
    if has_image and not text:
        return {
            "clarification": "Photo captured. Add one phrase for higher-confidence cards unless GPT vision is configured.",
            "cards": [{
                "title": "Review captured chore area",
                "reason": "The server fallback cannot inspect pixels without a configured GPT endpoint.",
                "actionType": "chore",
                "steps": ["Name the visible chore", "Pick the first action", "Set a reminder if needed"],
                "priority": "low",
                "dueAt": _iso_minutes(30),
                "sourceRefs": [_source_ref(payload)],
                "confidence": 0.58,
            }],
        }

    pieces = _split_tasks(text or "review this chore")
    return {
        "clarification": None,
        "cards": [_card_for_piece(piece, payload) for piece in pieces[:4]],
    }


def _split_tasks(text):
    text = re.sub(r"\bthen\b", " and ", text, flags=re.IGNORECASE)
    return [piece.strip() for piece in re.split(r"\s+(?:and|also|plus)\s+|[,;]", text) if piece.strip()]


def _card_for_piece(piece, payload):
    lower = piece.lower()
    if any(term in lower for term in ["buy", "pick up", "grocery", "detergent", "milk", "restock"]):
        action_type = "shopping"
        title = f"Add shopping item: {_sentence_case(piece)}"
        steps = ["Confirm the item", "Add it to the list", "Mark done after purchase"]
    elif any(term in lower for term in ["email", "reply", "inbox", "message"]):
        action_type = "email_followup"
        title = f"Follow up: {_sentence_case(piece)}"
        steps = ["Open the related message", "Draft a response", "Mark done after sending"]
    elif any(term in lower for term in ["remind", "before", "after", "tomorrow", "tonight", "deadline"]):
        action_type = "reminder"
        title = f"Schedule reminder: {_sentence_case(piece)}"
        steps = ["Confirm timing", "Schedule the reminder", "Complete or snooze"]
    else:
        action_type = "chore"
        title = f"Finish chore: {_sentence_case(piece)}"
        steps = ["Clear the area", "Complete one pass", "Return items to place"]

    priority = "high" if any(term in lower for term in ["urgent", "guest", "deadline"]) else "medium"
    return {
        "title": title,
        "reason": "Generated from your captured chore context.",
        "actionType": action_type,
        "steps": steps,
        "priority": priority,
        "dueAt": _iso_minutes(45) if priority == "high" else None,
        "sourceRefs": [_source_ref(payload)],
        "confidence": 0.82 if payload.get("type") == "mixed" else 0.76,
    }


def _source_ref(payload):
    input_type = payload.get("type")
    if input_type in {"image", "mixed"}:
        return {"type": "image", "label": "From photo"}
    if input_type == "audio":
        return {"type": "audio", "label": "From voice"}
    return {"type": "text", "label": "From text"}


def _sentence_case(value):
    value = re.sub(r"^i need to\s+", "", value.strip(), flags=re.IGNORECASE)
    return value[:1].upper() + value[1:] if value else "New task"


def _iso_minutes(minutes):
    return (datetime.now(timezone.utc) + timedelta(minutes=minutes)).isoformat()
