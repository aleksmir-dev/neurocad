# core/engine/lib/llm/agents/_54_policy/service.py

"""Service for the _54_policy agent: generate a privacy policy.

One LLM call (with retries on empty / too-short text) → markdown
document. Not JSON, not HTML — plain markdown, ready to be saved as
User.policy.

Called from:
  - _54_policy/route.py — HTTP POST /_54_policy/generate;
  - (legacy) POST /domain/legal/generate with which="policy".

Returns:
    {"text": "<markdown>", "error": None}          — success
    {"text": None, "error": "<reason>"}            — failure
"""

import asyncio
from typing import Any, Dict, Optional

from neurocad.utils.log import Log

from .constants import (
    BASE_DELAY,
    FENCE_CLOSE_RE,
    FENCE_OPEN_RE,
    MAX_ATTEMPTS,
    MAX_TEXT_LEN,
    MIN_TEXT_LEN,
    RETRY_MARKERS,
)
from .prompt import build_system_prompt, build_user_message

_FALLBACK_LOG = Log()


class CoreEngineLibLlmAgentsPolicyService:
    """Generate a privacy policy (one step, no state)."""

    # ------------------------------------------------------------------ #
    # public entry point
    # ------------------------------------------------------------------ #
    @classmethod
    async def generate(
        cls,
        *,
        provider: Any,
        owner_name: str = "",
        home_title: str = "",
        home_desc: str = "",
        home_text: str = "",
        site_host: str = "",
        history: Optional[list] = None,
        emit: Optional[Any] = None,
        log: Optional[Log] = None,
    ) -> Dict[str, Any]:
        """Generate one policy document."""
        log = log or _FALLBACK_LOG

        if emit:
            await emit({
                "type": "step",
                "step": "policy",
                "message": "Готовлю политику...",
            })

        system_prompt = build_system_prompt()
        user_content = build_user_message(
            owner_name=owner_name,
            home_title=home_title,
            home_desc=home_desc,
            home_text=home_text,
            site_host=site_host,
        )

        messages: list = [
            {"role": "system", "content": system_prompt},
        ]
        for m in (history or []):
            role = m.get("role")
            content = m.get("content")
            if role in ("user", "assistant") and content:
                messages.append({"role": role, "content": str(content)})
        messages.append({"role": "user", "content": user_content})

        last_error = ""
        text: Optional[str] = None
        attempt = 0

        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                raw = await provider.generate_completion(
                    messages, max_tokens=200000,
                )
            except Exception as e:
                last_error = f"LLM error: {e}"
                await log.log_warning(
                    target="llm._54_policy",
                    message=(
                        f"attempt {attempt}/{MAX_ATTEMPTS} failed: "
                        f"{last_error}"
                    ),
                )
            else:
                text = cls._extract_markdown(raw)
                if text and len(text) >= MIN_TEXT_LEN:
                    break
                last_error = "empty or too-short response"
                await log.log_warning(
                    target="llm._54_policy",
                    message=(
                        f"attempt {attempt}/{MAX_ATTEMPTS}: "
                        f"{last_error}"
                    ),
                )
                text = None

            if not any(marker in last_error for marker in RETRY_MARKERS):
                break

            if attempt < MAX_ATTEMPTS:
                delay = BASE_DELAY * (2 ** (attempt - 1))
                await log.log_info(
                    target="llm._54_policy",
                    message=f"retry in {delay}s",
                )
                await asyncio.sleep(delay)

        if not text:
            await log.log_error(
                target="llm._54_policy",
                message=(
                    f"failed after {attempt} attempt(s): "
                    f"{last_error}"
                ),
            )
            return {
                "text": None,
                "error": last_error or "no content",
            }

        if len(text) > MAX_TEXT_LEN:
            text = text[:MAX_TEXT_LEN]

        await log.log_info(
            target="llm._54_policy",
            message=f"ok, {len(text)} chars",
        )
        return {"text": text, "error": None}

    # ------------------------------------------------------------------ #
    # markdown extraction
    # ------------------------------------------------------------------ #
    @staticmethod
    def _extract_markdown(raw: Any) -> str:
        """Pull the markdown body out of the model response.

        Accepts:
          - a clean markdown string;
          - a markdown string wrapped in ``` or ```markdown fences;
          - text with a short prose preface and a trailing "Готово."

        Strips only the fences. Does NOT strip prose — if the model
        wrote "Конечно, вот политика:", that would end up in the saved
        text. The prompt explicitly forbids it, and the frontend
        previews the result before saving.

        Returns "" if there is nothing usable.
        """
        if not raw:
            return ""

        # Provider may return a dict (OpenAI-style) — extract text.
        if isinstance(raw, dict):
            for key in ("content", "text", "message"):
                v = raw.get(key)
                if isinstance(v, str):
                    raw = v
                    break
            else:
                choices = raw.get("choices")
                if isinstance(choices, list) and choices:
                    first = choices[0]
                    if isinstance(first, dict):
                        msg = first.get("message") or {}
                        if isinstance(msg, dict) and isinstance(msg.get("content"), str):
                            raw = msg["content"]
                if not isinstance(raw, str):
                    raw = str(raw)

        if not isinstance(raw, str):
            raw = str(raw)

        s = raw.strip()
        s = FENCE_OPEN_RE.sub("", s)
        s = FENCE_CLOSE_RE.sub("", s)
        return s.strip()