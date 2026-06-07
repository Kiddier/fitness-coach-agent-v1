"""LLM client.

Wraps the Groq chat-completions API and exposes a single
`generate_json(system, user, schema)` callable. The provider is
swappable — replace the body of `generate_json` to point at any
OpenAI-compatible endpoint or another SDK; nothing in the rest of
the codebase imports the provider directly.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from groq import Groq

from app.config import get_settings

log = logging.getLogger(__name__)

_client: Groq | None = None


def _get_client() -> Groq:
    global _client
    if _client is None:
        _client = Groq(api_key=get_settings().groq_api_key)
    return _client


def generate_json(system: str, user: str, schema: dict) -> dict[str, Any]:
    """Call the LLM with JSON-mode output. Raises on parse failure.

    The `schema` argument is accepted for interface compatibility but
    NOT serialised into the prompt — Llama-class models tend to echo
    JSON-Schema meta-text (e.g. the inner "description" of a property)
    as the actual value. The expected shape is described in the system
    prompt with a worked example instead.
    """
    del schema  # unused; field spec lives in the system prompt now.
    settings = get_settings()
    resp = _get_client().chat.completions.create(
        model=settings.groq_model,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        response_format={"type": "json_object"},
        temperature=0.6,
    )
    text = resp.choices[0].message.content or "{}"
    log.debug("LLM response: %s", text[:500])
    return json.loads(text)
