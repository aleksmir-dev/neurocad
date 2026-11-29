# core/engine/lib/llm/agents/_52_effect_edit/service.py

"""Service for the _52_effect_edit agent: edit an existing CSS effect.

One LLM call (with retries on validation) → new full CSS of the
effect, plus optional new_id / new_label (if the edit changes the
meaning of the effect).

Called from:
  - websocket/fx.py (_run_effect_edit) — WS type effect_edit;
  - _52_effect_edit/route.py — HTTP POST /_52_effect_edit/generate
    (optional, for testing).
"""

from __future__ import annotations

from typing import Any, Dict, Optional

from neurocad.utils.log import Log

from .constants import DEFAULT_JSON_RETRIES
from .effects import (
    extract_css,
    validate_css,
    validate_new_id,
)
from .prompt import CoreEngineLibLlmAgentsEffectEditPrompt
from .schema import (
    CoreEngineLibLlmAgentsEffectEditData,
    CoreEngineLibLlmAgentsEffectEditRequest,
    CoreEngineLibLlmAgentsEffectEditResponse,
)

_FALLBACK_LOG = Log()


class CoreEngineLibLlmAgentsEffectEditService:
    """Edit an existing CSS effect (one step, no state)."""

    @classmethod
    async def generate(
        cls,
        *,
        provider: Any,
        request: CoreEngineLibLlmAgentsEffectEditRequest,
        user: Optional[Dict[str, Any]] = None,
        emit: Optional[Any] = None,
        log: Optional[Log] = None,
    ) -> CoreEngineLibLlmAgentsEffectEditResponse:
        """Edit an existing effect CSS.

        Returns CoreEngineLibLlmAgentsEffectEditResponse:
          success=True  → data.css / data.effect_id /
                          data.new_id / data.new_label
          success=False → error = reason
        """
        log = log or _FALLBACK_LOG

        effect_id = (request.effect_id or "").strip()
        if not effect_id:
            return CoreEngineLibLlmAgentsEffectEditResponse(
                success=False,
                error="Режим правки эффекта не активен: не передан effect_id.",
            )

        effect_css = (request.effect_css or "").strip()
        if not effect_css:
            return CoreEngineLibLlmAgentsEffectEditResponse(
                success=False,
                error="Режим правки эффекта не активен: не передан effect_css.",
            )

        existing_ids = [
            str(x).strip()
            for x in (request.existing_effect_ids or [])
            if isinstance(x, (str, int)) and str(x).strip()
        ]

        prompt = CoreEngineLibLlmAgentsEffectEditPrompt.build_edit(
            message=request.message,
            effect_id=effect_id,
            effect_css=effect_css,
            effect_label=request.effect_label,
            existing_effect_ids=existing_ids,
        )

        last_reason = ""
        for attempt in range(DEFAULT_JSON_RETRIES + 1):
            try:
                raw = await provider.generate_completion(
                    [{"role": "system", "content": prompt}],
                )
            except Exception as e:
                await log.log_error(
                    target="llm._52_effect_edit",
                    message=f"provider.chat failed (attempt {attempt + 1}): {e}",
                )
                last_reason = f"Ошибка LLM: {e}"
                continue

            text = _extract_text(raw)
            css, raw_new_id, raw_new_label = extract_css(text, effect_id)

            if not css:
                last_reason = "LLM вернула некорректный ответ (нет CSS)"
                await log.log_warning(
                    target="llm._52_effect_edit",
                    message=f"no css (attempt {attempt + 1})",
                )
                continue

            ok, reason = validate_css(css)
            if not ok:
                last_reason = reason
                await log.log_warning(
                    target="llm._52_effect_edit",
                    message=f"css invalid (attempt {attempt + 1}): {reason}",
                )
                continue

            new_id, new_label = validate_new_id(
                raw_new_id,
                raw_new_label,
                effect_id,
                existing_ids,
            )

            events = [{
                "type": "css",
                "effect_id": effect_id,
                "css": css,
                "new_id": new_id,
                "new_label": new_label,
            }]
            if emit is not None:
                for ev in events:
                    try:
                        await emit(ev)
                    except Exception:
                        pass

            return CoreEngineLibLlmAgentsEffectEditResponse(
                success=True,
                data=CoreEngineLibLlmAgentsEffectEditData(
                    css=css,
                    effect_id=effect_id,
                    new_id=new_id,
                    new_label=new_label,
                    message="Готово.",
                    events=events,
                ),
            )

        return CoreEngineLibLlmAgentsEffectEditResponse(
            success=False,
            error=last_reason or "Не удалось изменить эффект",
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