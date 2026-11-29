# core/engine/lib/llm/agents/_51_effect/service.py

"""Service for the _51_effect agent: generate a CSS effect draft.

One LLM call (with retries on JSON / validation) → draft
{id, label, css, media}. Called from:
  - websocket/fx.py (_run_create_effect) — WS type create_effect;
  - _51_effect/route.py — HTTP POST /_51_effect/generate (optional).
"""

from __future__ import annotations

from typing import Any, Dict, Optional

from neurocad.utils.log import Log

from .constants import DEFAULT_JSON_RETRIES
from .effects import (
    extract_json,
    normalize_draft,
    validate_draft,
)
from .prompt import CoreEngineLibLlmAgentsEffectPrompt
from .schema import (
    CoreEngineLibLlmAgentsEffectData,
    CoreEngineLibLlmAgentsEffectDraft,
    CoreEngineLibLlmAgentsEffectRequest,
    CoreEngineLibLlmAgentsEffectResponse,
)

_FALLBACK_LOG = Log()


class CoreEngineLibLlmAgentsEffectService:
    """Generate an effect draft (one step, no state)."""

    @classmethod
    async def generate(
        cls,
        *,
        provider: Any,
        request: CoreEngineLibLlmAgentsEffectRequest,
        user: Optional[Dict[str, Any]] = None,
        emit: Optional[Any] = None,
        log: Optional[Log] = None,
    ) -> CoreEngineLibLlmAgentsEffectResponse:
        """Generate / refine an effect draft.

        Returns CoreEngineLibLlmAgentsEffectResponse:
          success=True  → data.draft = {id, label, css, media}
          success=False → error = reason
        """
        log = log or _FALLBACK_LOG

        taken = list(request.existing_effect_ids or [])
        prev = (
            request.previous_draft.model_dump()
            if request.previous_draft is not None
            else None
        )

        prompt = CoreEngineLibLlmAgentsEffectPrompt.build_create(
            message=request.message,
            previous_draft=prev,
            existing_effect_ids=taken,
        )

        last_reason = ""
        for attempt in range(DEFAULT_JSON_RETRIES + 1):
            try:
                raw = await provider.generate_completion(
                    [{"role": "system", "content": prompt}],
                )
            except Exception as e:
                await log.log_error(
                    target="llm._51_effect",
                    message=f"provider.chat failed (attempt {attempt + 1}): {e}",
                )
                last_reason = f"Ошибка LLM: {e}"
                continue

            text = _extract_text(raw)
            draft = extract_json(text)
            if draft is None:
                last_reason = "LLM вернула невалидный JSON"
                await log.log_warning(
                    target="llm._51_effect",
                    message=f"invalid JSON (attempt {attempt + 1})",
                )
                continue

            ok, reason = validate_draft(draft, taken_ids=taken)
            if not ok:
                last_reason = reason
                await log.log_warning(
                    target="llm._51_effect",
                    message=f"draft invalid (attempt {attempt + 1}): {reason}",
                )
                continue

            draft = normalize_draft(draft, taken_ids=taken)
            result = CoreEngineLibLlmAgentsEffectDraft(
                id=draft["id"],
                label=draft["label"],
                css=draft["css"],
                media=draft.get("media"),
            )

            events = [{"type": "draft", "draft": result.model_dump()}]
            if emit is not None:
                for ev in events:
                    try:
                        await emit(ev)
                    except Exception:
                        pass

            return CoreEngineLibLlmAgentsEffectResponse(
                success=True,
                data=CoreEngineLibLlmAgentsEffectData(
                    draft=result,
                    events=events,
                ),
            )

        return CoreEngineLibLlmAgentsEffectResponse(
            success=False,
            error=last_reason or "Не удалось сгенерировать черновик эффекта",
        )


# ── helpers ──────────────────────────────────────────────────────────

def _extract_text(raw: Any) -> str:
    """Extract text from the provider response (str / dict / object)."""
    if raw is None:
        return ""
    if isinstance(raw, str):
        return raw
    if isinstance(raw, dict):
        for key in ("content", "text", "message"):
            v = raw.get(key)
            if isinstance(v, str):
                return v
        choices = raw.get("choices")
        if isinstance(choices, list) and choices:
            first = choices[0]
            if isinstance(first, dict):
                msg = first.get("message") or {}
                if isinstance(msg, dict) and isinstance(msg.get("content"), str):
                    return msg["content"]
    return str(raw)