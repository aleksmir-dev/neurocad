# core/engine/lib/llm/agents/_53_effect_rename/service.py

"""Service for the _53_effect_rename agent: rename an existing CSS effect.

The agent does NOT change the id or the CSS — it only proposes a new
label and a new SVG miniature. Both the id and the CSS are returned
unchanged.

Called from:
  - websocket/fx.py (_run_effect_rename) — WS type effect_rename;
  - _53_effect_rename/route.py — HTTP POST /_53_effect_rename/generate
    (optional, for testing).
"""

from __future__ import annotations

from typing import Any, Dict, Optional

from neurocad.utils.log import Log

from .constants import DEFAULT_JSON_RETRIES
from .effects import (
    parse_response,
    validate_label,
    validate_media,
)
from .prompt import CoreEngineLibLlmAgentsEffectRenamePrompt
from .schema import (
    CoreEngineLibLlmAgentsEffectRenameData,
    CoreEngineLibLlmAgentsEffectRenameRequest,
    CoreEngineLibLlmAgentsEffectRenameResponse,
)

_FALLBACK_LOG = Log()


class CoreEngineLibLlmAgentsEffectRenameService:
    """Rename an existing CSS effect (one step, no state)."""

    @classmethod
    async def generate(
        cls,
        *,
        provider: Any,
        request: CoreEngineLibLlmAgentsEffectRenameRequest,
        user: Optional[Dict[str, Any]] = None,
        emit: Optional[Any] = None,
        log: Optional[Log] = None,
    ) -> CoreEngineLibLlmAgentsEffectRenameResponse:
        """Propose a new label + SVG icon for an effect.

        Returns CoreEngineLibLlmAgentsEffectRenameResponse:
          success=True  → data.css (unchanged) / data.effect_id (unchanged) /
                          data.new_label / data.new_media
          success=False → error = reason
        """
        log = log or _FALLBACK_LOG

        effect_id = (request.effect_id or "").strip()
        if not effect_id:
            return CoreEngineLibLlmAgentsEffectRenameResponse(
                success=False,
                error="Режим переименования не активен: не передан effect_id.",
            )

        effect_css = (request.effect_css or "").strip()
        if not effect_css:
            return CoreEngineLibLlmAgentsEffectRenameResponse(
                success=False,
                error="Режим переименования не активен: не передан effect_css.",
            )

        prompt = CoreEngineLibLlmAgentsEffectRenamePrompt.build_rename(
            message=request.message,
            effect_id=effect_id,
            effect_css=effect_css,
            effect_label=request.effect_label,
            existing_effect_ids=request.existing_effect_ids,
        )

        last_reason = ""
        for attempt in range(DEFAULT_JSON_RETRIES + 1):
            try:
                raw = await provider.generate_completion(
                    [{"role": "system", "content": prompt}],
                )
            except Exception as e:
                await log.log_error(
                    target="llm._53_effect_rename",
                    message=f"provider.chat failed (attempt {attempt + 1}): {e}",
                )
                last_reason = f"Ошибка LLM: {e}"
                continue

            text = _extract_text(raw)
            raw_label, raw_media = parse_response(text)

            clean_label = validate_label(raw_label)
            if not clean_label:
                last_reason = "LLM не вернула валидный new_label"
                await log.log_warning(
                    target="llm._53_effect_rename",
                    message=f"no label (attempt {attempt + 1})",
                )
                continue

            clean_media = validate_media(raw_media)

            events = [{
                "type": "css",
                "effect_id": effect_id,
                "css": effect_css,       # unchanged
                "new_label": clean_label,
                "new_media": clean_media,
            }]
            if emit is not None:
                for ev in events:
                    try:
                        await emit(ev)
                    except Exception:
                        pass

            return CoreEngineLibLlmAgentsEffectRenameResponse(
                success=True,
                data=CoreEngineLibLlmAgentsEffectRenameData(
                    css=effect_css,       # unchanged
                    effect_id=effect_id,  # unchanged
                    new_label=clean_label,
                    new_media=clean_media,
                    message="Готово.",
                    events=events,
                ),
            )

        return CoreEngineLibLlmAgentsEffectRenameResponse(
            success=False,
            error=last_reason or "Не удалось переименовать эффект",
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