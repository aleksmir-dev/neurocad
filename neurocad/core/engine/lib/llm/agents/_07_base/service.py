# core/engine/lib/llm/agents/_07_base/service.py

"""Orchestrator for the _07_base agent (base template).

One `stage` per call:
  brief    — dialog: ask one question at a time until ready.
  base     — ONE LLM call: pick 2–4 sections, return HTML+CSS for
             each chosen section at once. `content` is a SLOT
             (<main data-slot="content">), not filled.
  section  — ONE LLM call for ONE section: fill it with real content
             (header / sidebar / footer). The service SKIPS `content`
             — it is a slot for child pages.
  done     — nothing to generate; assemble the final HTML+CSS.

State lives in request.state (PageState.to_dict()).
"""

import json
import logging
import os
from datetime import datetime
from typing import Any, Dict, List, Optional

from .constants import (
    CONTENT_SLOT_ATTR,
    DEFAULT_EFFECTS_MODE,
    DEFAULT_JSON_RETRIES,
    DEFAULT_N_EFFECTS,
    MAX_SECTIONS,
    MIN_SECTIONS,
    SECTION_NAMES,
    VALID_EFFECTS_MODES,
)
from .css_ops import collect_css, strip_effects, upsert_effects
from .effects import sample_effects
from .html_ops import replace_section
from .prompt import CoreEngineLibLlmAgentsBasePrompt
from .schema import CoreEngineLibLlmAgentsBaseRequest
from .state import PageState

logger = logging.getLogger(__name__)

DEBUG_DIR = os.path.join(os.path.dirname(__file__), "debug")


class CoreEngineLibLlmAgentsBaseService:
    """Single entry point: brief / base / section / done."""

    # ------------------------------------------------------------------ #
    # debug
    # ------------------------------------------------------------------ #
    @classmethod
    def _dump_debug(cls, stage: str, content: str) -> None:
        try:
            os.makedirs(DEBUG_DIR, exist_ok=True)
            ts = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            path = os.path.join(DEBUG_DIR, f"{ts}_{stage}.txt")
            with open(path, "w", encoding="utf-8") as f:
                f.write(content)
            logger.debug("[DEBUG] Raw response saved to: %s", path)
        except Exception as e:  # pragma: no cover
            logger.warning("[DEBUG] Failed to save raw response: %s", e)

    # ------------------------------------------------------------------ #
    # json helpers
    # ------------------------------------------------------------------ #
    @classmethod
    def _strip_markdown_fences(cls, content: str) -> str:
        content = content.strip()
        if content.startswith("```json"):
            content = content[7:]
        elif content.startswith("```"):
            content = content[3:]
        if content.endswith("```"):
            content = content[:-3]
        return content.strip()

    @classmethod
    def _extract_json_object(cls, content: str) -> str:
        start = content.find("{")
        end = content.rfind("}")
        if start == -1 or end == -1 or end <= start:
            raise ValueError("No JSON object found in response")
        return content[start:end + 1]

    @classmethod
    def _parse_json(cls, content: str) -> dict:
        cleaned = cls._strip_markdown_fences(content)
        json_str = cls._extract_json_object(cleaned)
        try:
            return json.loads(json_str)
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON: {e}")

    # ------------------------------------------------------------------ #
    # provider helpers
    # ------------------------------------------------------------------ #
    @classmethod
    def _check_finish_reason(cls, raw: Any) -> None:
        reason = None
        if isinstance(raw, dict):
            reason = raw.get("finish_reason")
            if reason is None and isinstance(raw.get("choices"), list) and raw["choices"]:
                reason = raw["choices"][0].get("finish_reason")
        if reason == "length":
            raise ValueError(
                "LLM обрезала ответ по max_tokens. Увеличьте лимит "
                "или упростите запрос."
            )

    @classmethod
    async def _chat(cls, provider: Any, messages: List[Dict[str, Any]]) -> str:
        raw = await provider.generate_completion(messages, max_tokens=8192)
        cls._check_finish_reason(raw)

        if isinstance(raw, str):
            content = raw.strip()
        elif isinstance(raw, dict):
            content = (raw.get("content") or "").strip()
        else:
            content = str(raw).strip()

        return cls._strip_markdown_fences(content)

    @classmethod
    async def _chat_json_with_retry(
        cls,
        provider: Any,
        messages: List[Dict[str, Any]],
        stage: str,
        retries: int = DEFAULT_JSON_RETRIES,
    ) -> dict:
        last_content = await cls._chat(provider, messages)
        cls._dump_debug(stage, last_content)

        for attempt in range(1, retries + 1):
            try:
                return cls._parse_json(last_content)
            except ValueError as e:
                cls._dump_debug(f"{stage}_broken_json_attempt{attempt}", last_content)
                if attempt == retries:
                    raise ValueError(
                        f"LLM не вернула валидный JSON за {retries} попыток: {e}"
                    )
                messages = [
                    *messages,
                    {"role": "assistant", "content": last_content},
                    {
                        "role": "user",
                        "content": (
                            "Твой предыдущий ответ не является валидным JSON. "
                            "Верни ТОЛЬКО валидный JSON-объект, начни с { и "
                            "закончи }. Без markdown, без текста вне JSON."
                        ),
                    },
                ]
                last_content = await cls._chat(provider, messages)
                cls._dump_debug(f"{stage}_retry{attempt}", last_content)

        raise ValueError("Unreachable")  # pragma: no cover

    # ------------------------------------------------------------------ #
    # state helpers
    # ------------------------------------------------------------------ #
    @classmethod
    def _load_state(
        cls,
        request: CoreEngineLibLlmAgentsBaseRequest,
    ) -> PageState:
        if request.state:
            state = PageState.from_dict(request.state)
        else:
            state = PageState()
        state.ensure_sections()
        return state

    @classmethod
    def _request_messages(
        cls,
        state: PageState,
        system_prompt: str,
        user_content: str,
    ) -> List[Dict[str, Any]]:
        messages: List[Dict[str, Any]] = [
            {"role": "system", "content": system_prompt},
        ]
        for msg in state.history:
            role = msg.get("role")
            content = msg.get("content")
            if role in ("user", "assistant") and content:
                messages.append({"role": role, "content": content})
        messages.append({"role": "user", "content": user_content})
        return messages

    # ------------------------------------------------------------------ #
    # stage: brief
    # ------------------------------------------------------------------ #
    @classmethod
    async def _stage_brief(
        cls,
        provider: Any,
        request: CoreEngineLibLlmAgentsBaseRequest,
        state: PageState,
    ) -> Dict[str, Any]:
        system_prompt = CoreEngineLibLlmAgentsBasePrompt.build_brief()
        messages = cls._request_messages(state, system_prompt, request.prompt)

        content = await cls._chat(provider, messages)
        cls._dump_debug("brief", content)

        try:
            data = cls._parse_json(content)
        except ValueError:
            logger.warning("Brief: JSON broken, fallback to text analysis.")
            question = content.strip() if "?" in content else None
            state.history.append({"role": "user", "content": request.prompt})
            state.history.append({"role": "assistant", "content": content})
            return {
                "question": question,
                "ready": False,
                "warning": "LLM вернула не-JSON." if not question else None,
                "state": state.to_dict(),
            }

        ready = bool(data.get("ready", False))
        color_hint = (data.get("color_hint") or "").strip() or None

        state.history.append({"role": "user", "content": request.prompt})
        state.history.append({"role": "assistant", "content": content})
        if ready:
            state.brief_ready = True
            if color_hint:
                state.color_hint = color_hint

        return {
            "question": data.get("question"),
            "ready": ready,
            "state": state.to_dict(),
        }

    # ------------------------------------------------------------------ #
    # stage: base (all sections at once)
    # ------------------------------------------------------------------ #
    @classmethod
    async def _stage_base(
        cls,
        provider: Any,
        request: CoreEngineLibLlmAgentsBaseRequest,
        state: PageState,
    ) -> Dict[str, Any]:
        system_prompt = CoreEngineLibLlmAgentsBasePrompt.build_base(
            color_hint=state.color_hint,
        )
        messages = cls._request_messages(state, system_prompt, request.prompt)

        data = await cls._chat_json_with_retry(provider, messages, stage="base")

        # ---- parse "sections" ----
        raw_sections = data.get("sections") or []
        if not isinstance(raw_sections, list):
            raise ValueError("base: 'sections' is not a list")

        cleaned: List[str] = []
        seen: set = set()
        for item in raw_sections:
            if not isinstance(item, str):
                continue
            name = item.strip().lower()
            if name not in SECTION_NAMES:
                continue
            if name in seen:
                continue
            seen.add(name)
            cleaned.append(name)

        if len(cleaned) < MIN_SECTIONS:
            raise ValueError(
                f"base: model picked {len(cleaned)} sections, "
                f"minimum is {MIN_SECTIONS}"
            )

        cleaned = cleaned[:MAX_SECTIONS]
        state.sections = cleaned

        # ---- parse "html" ----
        raw_html = data.get("html") or {}
        if not isinstance(raw_html, dict):
            raise ValueError("base: 'html' is not an object")

        html_parts: List[str] = []
        for name in cleaned:
            chunk = (raw_html.get(name) or "").strip()
            if not chunk:
                raise ValueError(f"base: empty html for section '{name}'")
            html_parts.append(chunk)

        state.html = "\n".join(html_parts)

        # ---- parse "css" ----
        raw_css = data.get("css") or {}
        if not isinstance(raw_css, dict):
            raise ValueError("base: 'css' is not an object")

        css_by_section: Dict[str, str] = {}
        for name in cleaned:
            chunk = (raw_css.get(name) or "").strip()
            if not chunk:
                raise ValueError(f"base: empty css for section '{name}'")
            css_by_section[name] = chunk

        state.css_by_section = {**state.css_by_section, **css_by_section}
        state.base_ready = True
        state.ensure_sections()

        return {
            "html": state.html,
            "css": collect_css(state.css_by_section),
            "css_by_section": dict(state.css_by_section),
            "sections": list(state.sections),
            "state": state.to_dict(),
        }

    # ------------------------------------------------------------------ #
    # stage: section (fill one section, NEVER content)
    # ------------------------------------------------------------------ #
    @classmethod
    async def _stage_section(
        cls,
        provider: Any,
        request: CoreEngineLibLlmAgentsBaseRequest,
        state: PageState,
    ) -> Dict[str, Any]:
        target = request.target_section or state.next_pending_section()
        if not target:
            raise ValueError("section: no pending section")
        if target not in SECTION_NAMES:
            raise ValueError(f"section: unknown section '{target}'")
        if target not in state.sections:
            raise ValueError(
                f"section: '{target}' is not in the chosen sections "
                f"{state.sections}"
            )

        # CRITICAL: `content` is a SLOT, never filled by this agent.
        if target == CONTENT_SLOT_ATTR:
            state.mark_section_slot(target)
            return {
                "html": "",
                "css": collect_css(state.css_by_section),
                "css_by_section": dict(state.css_by_section),
                "section": target,
                "state": state.to_dict(),
            }

        mode = request.effects_mode or DEFAULT_EFFECTS_MODE
        if mode not in VALID_EFFECTS_MODES:
            raise ValueError(f"section: bad effects_mode '{mode}'")

        n_effects = (
            request.n_effects
            if request.n_effects is not None
            else DEFAULT_N_EFFECTS
        )
        picked = sample_effects(n=n_effects, seed=request.seed)

        base_css = strip_effects(state.css_by_section.get(target, ""))

        system_prompt = CoreEngineLibLlmAgentsBasePrompt.build_section(
            target_section=target,
            current_html=state.html,
            base_css=base_css,
            color_hint=state.color_hint,
            effects=picked,
            seed=request.seed,
        )
        user_content = (
            f"Задача: {request.prompt or 'Наполни секцию по брифу'}\n"
            f"Верни обновлённый HTML секции «{target}» и только новые "
            f"CSS-правила для неё."
        )
        messages = cls._request_messages(state, system_prompt, user_content)

        data = await cls._chat_json_with_retry(
            provider, messages, stage=f"section_{target}"
        )

        new_section_html = (data.get("html") or "").strip()
        new_section_css = data.get("css") or ""

        if not new_section_html:
            raise ValueError(f"section '{target}': empty HTML")
        if not isinstance(new_section_css, str):
            raise ValueError(
                f"section '{target}': css is not a string "
                f"({type(new_section_css).__name__})"
            )

        state.html = replace_section(state.html, target, new_section_html)
        state.css_by_section[target] = upsert_effects(
            state.css_by_section.get(target, ""),
            target,
            new_section_css,
            mode=mode,
        )
        state.mark_section_done(target)

        return {
            "html": new_section_html,
            "css": collect_css(state.css_by_section),
            "css_by_section": dict(state.css_by_section),
            "section": target,
            "state": state.to_dict(),
        }

    # ------------------------------------------------------------------ #
    # main
    # ------------------------------------------------------------------ #
    @classmethod
    async def generate(
        cls,
        *,
        provider: Any,
        request: CoreEngineLibLlmAgentsBaseRequest,
        user: Optional[dict] = None,
    ) -> Dict[str, Any]:
        """Dispatch by request.stage. Returns a plain dict for the route."""
        state = cls._load_state(request)

        if request.stage == "brief":
            return await cls._stage_brief(provider, request, state)
        if request.stage == "base":
            return await cls._stage_base(provider, request, state)
        if request.stage == "section":
            return await cls._stage_section(provider, request, state)
        if request.stage == "done":
            return {
                "html": state.html,
                "css": collect_css(state.css_by_section),
                "css_by_section": dict(state.css_by_section),
                "state": state.to_dict(),
            }

        raise ValueError(f"Неизвестный stage: {request.stage}")