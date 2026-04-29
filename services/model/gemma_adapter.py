import json
import os
import re
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Set

from prompts import CARD_SCHEMA_HINT, SYSTEM_PROMPT


MODEL = os.getenv("GEMMA_MODEL", "google/gemma-4-E2B-it")
BASE_URL = os.getenv("GEMMA_OPENAI_BASE_URL", "").rstrip("/")
API_KEY = os.getenv("GEMMA_API_KEY", "local-dev")


def process_chore_input(payload):
    if BASE_URL:
        try:
            return _call_openai_compatible(payload)
        except Exception as exc:  # pragma: no cover - fallback is intentional for demos.
            print(f"Gemma endpoint unavailable, using fallback: {exc}")
    return _fallback_agent(payload)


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
        "temperature": 0.2,
        "response_format": {"type": "json_object"},
    }
    request = urllib.request.Request(
        f"{BASE_URL}/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {API_KEY}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=45) as response:
        data = json.loads(response.read().decode("utf-8"))
    content_text = data["choices"][0]["message"]["content"]
    parsed = json.loads(content_text)
    return _validate_response(parsed, payload)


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
            "clarification": "Photo captured. Add one phrase for higher-confidence cards unless Gemma vision is configured.",
            "cards": [{
                "title": "Review captured chore area",
                "reason": "The server fallback cannot inspect pixels without a configured Gemma endpoint.",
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
