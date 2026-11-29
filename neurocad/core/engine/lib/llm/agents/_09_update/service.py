# core/engine/lib/llm/agents/_09_update/service.py

"""Orchestrator for the _09_update agent (update the whole page).

Pipeline (one LLM call per step):

    brief   — dialog: clarify what to change. Sets brief_ready.
    detect  — read the page, pick layers + sections. Sets
              detect_done, fills state.layers / state.sections.
    styles  — rewrite the global page CSS (replace). One step.
    effects — per-section visual effects: one step per section.
    content — per-section text rewrite: one step per section.
    svg     — per-section inline SVG: one step per section.
    done    — nothing to generate; assemble new_html / new_css.

Two calling conventions are supported:

1. HTTP route (``POST /_09_update/generate``) — the client passes an
   explicit ``stage`` ("brief" / "detect" / "styles" / "effects" /
   "content" / "svg" / "done" / "next") and a ``state`` blob.

2. Dispatcher (``disp/pages.py::_run_stateful_agent``) — walks the
   run with a single stage name ("brief" / "base" / "section") and
   reads progress from generic helpers. ``UpdateState`` therefore
   also implements the ``PageState``-compatible surface used there:
   ``html``, ``css_by_section``, ``next_pending_section()``,
   ``mark_section_done()``, ``all_sections_done()``,
   ``base_ready``. ``_run_stateful_agent`` passes stage="base" for
   what is "detect" here and stage="section" for every per-section
   step (effects → content → svg), plus ``target_section``.

Section naming in state
-----------------------
``disp/pages.py`` stores ``target_section = state.next_pending_section()``
and later looks it up in ``state.sections`` to compute section_order.
So the per-section step queue is a flat list of ``"<layer>:<section>"``
keys (e.g. ``"effects:hero"``); ``sections`` holds those keys while the
loop runs, and is replaced with the real section names at ``done``.
"""

import json
import logging
import os
import re
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from .constants import (
    DEFAULT_EFFECTS_MODE,
    DEFAULT_JSON_RETRIES,
    DEFAULT_N_EFFECTS,
    LAYER_CONTENT,
    LAYER_EFFECTS,
    LAYER_STYLES,
    LAYER_SVG,
    MAX_CSS_LEN,
    MAX_HTML_LEN,
    VALID_EFFECTS_MODES,
    VALID_LAYERS,
)
from .css_ops import strip_effects, upsert_effects
from .effects import (
    extract_json,
    sample_effects,
    validate_content_payload,
    validate_effects_payload,
    validate_styles_payload,
    validate_svg_payload,
)
from .html_ops import extract_section, replace_section
from .prompt import CoreEngineLibLlmAgentsUpdatePrompt
from .schema import CoreEngineLibLlmAgentsUpdateRequest
from .state import UpdateState

logger = logging.getLogger(__name__)

DEBUG_DIR = os.path.join(os.path.dirname(__file__), "debug")

#: Layers processed per section, in this order, by the per-section loop.
SECTION_LAYERS = (LAYER_EFFECTS, LAYER_CONTENT, LAYER_SVG)

#: Key separator between layer and section in the step queue.
STEP_SEP = ":"


class CoreEngineLibLlmAgentsUpdateService:
    """Single entry point: brief / detect / styles / effects / content / svg / done."""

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
        content = (content or "").strip()
        if content.startswith("```json"):
            content = content[7:]
        elif content.startswith("```"):
            content = content[3:]
        if content.endswith("```"):
            content = content[:-3]
        return content.strip()

    @classmethod
    def _parse_json(cls, content: str) -> dict:
        cleaned = cls._strip_markdown_fences(content)
        data = extract_json(cleaned)
        if data is None:
            raise ValueError("No JSON object found in response")
        return data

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
    async def _chat(
        cls,
        provider: Any,
        messages: List[Dict[str, Any]],
        max_tokens: int = 200000,
    ) -> str:
        raw = await provider.generate_completion(messages, max_tokens=max_tokens)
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
        max_tokens: int = 200000,
    ) -> dict:
        last_content = await cls._chat(provider, messages, max_tokens=max_tokens)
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
                last_content = await cls._chat(provider, messages, max_tokens=max_tokens)
                cls._dump_debug(f"{stage}_retry{attempt}", last_content)

        raise ValueError("Unreachable")  # pragma: no cover

    # ------------------------------------------------------------------ #
    # history
    # ------------------------------------------------------------------ #
    @classmethod
    def _seed_history(cls, state, request) -> None:
        """Merge PageChat history from the request into state.history.

        The chat panel sends the previous turns with every request. The
        agent otherwise sees only the current message — so a terse reply
        like «да» (an answer to the router's clarifying question) has no
        context and the model cannot tell what to build. Merging keeps
        the full dialog available to every stage.

        Deduplicated by (role, content): state.history already holds the
        turns this agent itself appended on previous steps.
        """
        incoming = getattr(request, "history", None) or []
        if not incoming:
            return
        existing = {(m.get("role"), m.get("content")) for m in state.history}
        for msg in incoming[-30:]:
            role = msg.get("role")
            content = msg.get("content")
            if role in ("user", "assistant") and content:
                key = (role, content)
                if key not in existing:
                    state.history.append({"role": role, "content": content})
                    existing.add(key)

    # ------------------------------------------------------------------ #
    # state helpers
    # ------------------------------------------------------------------ #
    @classmethod
    def _load_state(
        cls,
        request: CoreEngineLibLlmAgentsUpdateRequest,
    ) -> UpdateState:
        if request.state:
            state = UpdateState.from_dict(request.state)
        else:
            state = UpdateState()

        # First call of a new run: snapshot the page.
        if not state.current_html and request.current_html:
            state.current_html = request.current_html
        if not state.current_css and request.current_css:
            state.current_css = request.current_css
        if not state.new_html:
            state.reset_to_current()

        return state

    @classmethod
    def _request_messages(
        cls,
        state: UpdateState,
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
    # step queue: "<layer>:<section>"
    # ------------------------------------------------------------------ #
    @classmethod
    def _build_steps(cls, state: UpdateState) -> List[str]:
        """Expand layers × sections into a flat list of step keys.

        ``styles`` is a single global step and is represented by the
        bare key "styles" (no section part).
        """
        steps: List[str] = []
        for layer in state.layers:
            if layer not in VALID_LAYERS:
                continue
            if layer == LAYER_STYLES:
                steps.append(LAYER_STYLES)
                continue
            for section in state.sections:
                steps.append(f"{layer}{STEP_SEP}{section}")
        return steps

    @staticmethod
    def _split_step(step: str) -> Tuple[str, Optional[str]]:
        if STEP_SEP in step:
            layer, section = step.split(STEP_SEP, 1)
            return layer, section
        return step, None

    @classmethod
    def _resolve_step(
        cls,
        request: CoreEngineLibLlmAgentsUpdateRequest,
        state: UpdateState,
    ) -> Optional[str]:
        """Return the current step key (or None if everything is done).

        Priority:
          1. explicit request.layer / request.section (HTTP callers);
          2. the queue position implied by state.layer_status;
          3. the first step from the freshly computed queue.
        """
        # Dispatcher convention: target_section carries the step key.
        target = getattr(request, "target_section", None)
        if target and not request.layer:
            if target in VALID_LAYERS or STEP_SEP in target:
                return target

        if request.layer and request.layer in VALID_LAYERS:
            if request.layer == LAYER_STYLES:
                return LAYER_STYLES
            if request.section:
                return f"{request.layer}{STEP_SEP}{request.section}"
            return request.layer

        if not state.detect_done:
            return None

        for step in cls._build_steps(state):
                layer, section = cls._split_step(step)
                if state.layer_status.get(layer, "pending") == "done":
                    continue
                if section and state.section_status.get(step) == "done":
                    continue
                return step
        return None

    @classmethod
    def _advance_step(cls, state: UpdateState, step: str) -> None:
        """Mark the step as done in state (section or whole layer)."""
        layer, section = cls._split_step(step)
        if layer == LAYER_STYLES or section is None:
            state.mark_layer_done(layer)
            return

        # Count how many sections of this layer are still unfinished
        # (the current one is still "pending" at this point).
        pending_left = [
            name
            for name in state.sections
            if name != section
            and state.section_status.get(f"{layer}{STEP_SEP}{name}", "pending") != "done"
        ]
        if pending_left:
            state.mark_layer_running(layer)
        else:
            state.mark_layer_done(layer)

    # ------------------------------------------------------------------ #
    # stage: brief
    # ------------------------------------------------------------------ #
    @classmethod
    async def _stage_brief(
        cls,
        provider: Any,
        request: CoreEngineLibLlmAgentsUpdateRequest,
        state: UpdateState,
    ) -> Dict[str, Any]:
        system_prompt = CoreEngineLibLlmAgentsUpdatePrompt.build_brief()
        messages = cls._request_messages(state, system_prompt, request.prompt or "")

        content = await cls._chat(provider, messages, max_tokens=200000)
        cls._dump_debug("brief", content)

        try:
            data = cls._parse_json(content)
        except ValueError:
            logger.warning("Brief: JSON broken, fallback to text analysis.")
            question = content.strip() if "?" in content else None
            state.history.append({"role": "user", "content": request.prompt or ""})
            state.history.append({"role": "assistant", "content": content})
            return {
                "question": question,
                "ready": False,
                "warning": "LLM вернула не-JSON." if not question else None,
                "state": state.to_dict(),
            }

        ready = bool(data.get("ready", False))
        color_hint = (data.get("color_hint") or "").strip() or None

        state.history.append({"role": "user", "content": request.prompt or ""})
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
    # stage: detect
    # ------------------------------------------------------------------ #
    @classmethod
    async def _stage_detect(
        cls,
        provider: Any,
        request: CoreEngineLibLlmAgentsUpdateRequest,
        state: UpdateState,
    ) -> Dict[str, Any]:
        system_prompt = CoreEngineLibLlmAgentsUpdatePrompt.build_detect(
            current_html=state.current_html,
            current_css=state.current_css,
        )
        messages = cls._request_messages(state, system_prompt, request.prompt or "")

        data = await cls._chat_json_with_retry(
            provider, messages, stage="detect", max_tokens=200000
        )

        # ---- layers ----
        raw_layers = data.get("layers") or []
        if not isinstance(raw_layers, list):
            raise ValueError("detect: 'layers' is not a list")
        layers: List[str] = []
        for item in raw_layers:
            if not isinstance(item, str):
                continue
            name = item.strip().lower()
            if name in VALID_LAYERS and name not in layers:
                layers.append(name)
        if not layers:
            raise ValueError("detect: model picked no layers")

        # ---- sections ----
        html = state.current_html or ""
        raw_sections = data.get("sections") or []
        if not isinstance(raw_sections, list):
            raise ValueError("detect: 'sections' is not a list")

        sections: List[str] = []
        for item in raw_sections:
            if not isinstance(item, str):
                continue
            name = item.strip().lower()
            if not name or name in sections:
                continue
            # Trust only sections that really exist in the page.
            if extract_section(html, name) is None:
                logger.warning("detect: section '%s' not found in HTML, skipped", name)
                continue
            sections.append(name)

        state.layers = layers
        state.sections = sections
        state.layer_status = {}
        state.section_status = {}
        for name in layers:
            state.layer_status[name] = "pending"
        # section_status is keyed by "<layer>:<section>": the same
        # section is processed once per layer.
        for name in sections:
            for layer in layers:
                if layer == LAYER_STYLES:
                    continue
                state.section_status[f"{layer}{STEP_SEP}{name}"] = "pending"
        state.detect_done = True

        # Page-level fallback: nothing per-section to do.
        if not sections:
            for name in layers:
                if name != LAYER_STYLES:
                    state.mark_layer_done(name)

        return {
            "layers": list(state.layers),
            "sections": list(state.sections),
            "next_action": "styles" if LAYER_STYLES in state.layers else "section",
            "state": state.to_dict(),
        }

    # ------------------------------------------------------------------ #
    # selector helpers (styles sanity check)
    # ------------------------------------------------------------------ #
    #: Selector-like tokens inside CSS: ".foo", "#bar", "tag" before "{".
    _SELECTOR_RE = re.compile(r"([^{}]+)\{")

    @classmethod
    def _selectors(cls, css: str) -> set:
        """Set of selector strings found in the stylesheet."""
        out = set()
        for block in cls._SELECTOR_RE.findall(css or ""):
            for part in block.split(","):
                sel = " ".join(part.split()).strip()
                if sel and not sel.startswith(("@", "/*", "}", ")")):
                    out.add(sel)
        return out

    @classmethod
    def _missing_selectors(cls, before: str, after: str) -> list:
        """Selectors present in `before` but gone from `after`."""
        return sorted(cls._selectors(before) - cls._selectors(after))

    # ------------------------------------------------------------------ #
    # stage: styles
    # ------------------------------------------------------------------ #
    @classmethod
    async def _stage_styles(
        cls,
        provider: Any,
        request: CoreEngineLibLlmAgentsUpdateRequest,
        state: UpdateState,
    ) -> Dict[str, Any]:
        base_css = state.new_css or state.current_css
        system_prompt = CoreEngineLibLlmAgentsUpdatePrompt.build_styles(
            user_prompt=request.prompt or "",
            current_css=strip_effects(base_css),
            current_html=state.new_html or state.current_html,
        )
        messages = cls._request_messages(state, system_prompt, request.prompt or "")

        data = await cls._chat_json_with_retry(
            provider, messages, stage="styles", max_tokens=200000
        )

        ok, reason, css = validate_styles_payload(data.get("css"))
        if not ok:
            raise ValueError(f"styles: {reason}")

        # A theme change must not silently drop selectors. Length alone
        # is a poor signal (the model reformats: 26k pretty-printed CSS
        # can legitimately come back as 8k minified), so compare the set
        # of top-level selectors instead.
        missing = cls._missing_selectors(strip_effects(base_css), css)
        if len(missing) > max(3, int(len(cls._selectors(strip_effects(base_css))) * 0.2)):
            retry_messages = [
                *messages,
                {"role": "assistant", "content": json.dumps({"css": css})},
                {
                    "role": "user",
                    "content": (
                        "В ответе потерялись правила для селекторов: "
                        f"{', '.join(missing[:10])}. "
                        "Верни ВЕСЬ CSS страницы целиком, сохранив все "
                        "селекторы и правила, и измени только то, что "
                        "просил пользователь. Только JSON {\"css\": ...}."
                    ),
                },
            ]
            data = await cls._chat_json_with_retry(
                provider, retry_messages, stage="styles_retry", max_tokens=200000
            )
            ok, reason, css = validate_styles_payload(data.get("css"))
            if not ok:
                raise ValueError(f"styles: {reason}")

        state.set_new_css(css)
        cls._advance_step(state, LAYER_STYLES)

        return {
            "layer": LAYER_STYLES,
            "html": None,
            "css": css,
            "state": state.to_dict(),
        }

    # ------------------------------------------------------------------ #
    # stage: one per-section layer step
    # ------------------------------------------------------------------ #
    @classmethod
    async def _stage_section_layer(
        cls,
        provider: Any,
        request: CoreEngineLibLlmAgentsUpdateRequest,
        state: UpdateState,
        layer: str,
        section: str,
    ) -> Dict[str, Any]:
        page_html = state.new_html or state.current_html
        section_html = extract_section(page_html, section)
        if section_html is None:
            # Nothing to change — skip the step instead of failing the run.
            logger.warning("section layer=%s: section '%s' not found, skipped", layer, section)
            state.mark_section_done(section)
            cls._advance_step(state, f"{layer}{STEP_SEP}{section}")
            return {
                "layer": layer,
                "section": section,
                "html": None,
                "css": None,
                "state": state.to_dict(),
                "warning": f"Секция '{section}' не найдена",
            }

        new_section_html: Optional[str] = None
        new_section_css: Optional[str] = None

        if layer == LAYER_EFFECTS:
            base_css = strip_effects(state.new_css or state.current_css, section)
            _n = getattr(request, 'n_effects', None) or DEFAULT_N_EFFECTS
            picked = sample_effects(n=_n, seed=getattr(request, 'seed', None))
            system_prompt = CoreEngineLibLlmAgentsUpdatePrompt.build_effects(
                section=section,
                section_html=section_html,
                base_css=base_css,
                user_prompt=request.prompt or "",
                effects=picked,
                color_hint=state.color_hint,
            )
            messages = cls._request_messages(state, system_prompt, request.prompt or "")
            data = await cls._chat_json_with_retry(
                provider, messages, stage=f"effects_{section}", max_tokens=200000
            )
            ok, reason, html, css = validate_effects_payload(
                data.get("html"), data.get("css")
            )
            if not ok:
                raise ValueError(f"effects/{section}: {reason}")
            mode = getattr(request, 'effects_mode', None) or DEFAULT_EFFECTS_MODE
            if mode not in VALID_EFFECTS_MODES:
                mode = DEFAULT_EFFECTS_MODE
            new_section_html = html
            new_section_css = css
            state.set_new_css(
                upsert_effects(state.new_css or state.current_css, section, css, mode=mode)
            )

        elif layer == LAYER_CONTENT:
            system_prompt = CoreEngineLibLlmAgentsUpdatePrompt.build_content(
                section=section,
                section_html=section_html,
                user_prompt=request.prompt or "",
            )
            messages = cls._request_messages(state, system_prompt, request.prompt or "")
            data = await cls._chat_json_with_retry(
                provider, messages, stage=f"content_{section}", max_tokens=200000
            )
            ok, reason, html = validate_content_payload(data.get("html"))
            if not ok:
                raise ValueError(f"content/{section}: {reason}")
            new_section_html = html

        elif layer == LAYER_SVG:
            system_prompt = CoreEngineLibLlmAgentsUpdatePrompt.build_svg(
                section=section,
                section_html=section_html,
                user_prompt=request.prompt or "",
            )
            messages = cls._request_messages(state, system_prompt, request.prompt or "")
            data = await cls._chat_json_with_retry(
                provider, messages, stage=f"svg_{section}", max_tokens=200000
            )
            ok, reason, html = validate_svg_payload(data.get("html"))
            if not ok:
                raise ValueError(f"svg/{section}: {reason}")
            new_section_html = html

        else:  # pragma: no cover - guarded by _resolve_step
            raise ValueError(f"Неизвестный слой: {layer}")

        if new_section_html is not None:
            state.set_new_html(
                replace_section(state.new_html or state.current_html, section, new_section_html)
            )

        # Record progress for this step. The per-layer queue is
        # "one section per step", so the section counter is the source
        # of truth; the layer becomes "done" when nothing is left.
        state.mark_section_done(f"{layer}{STEP_SEP}{section}")
        cls._advance_step(state, f"{layer}{STEP_SEP}{section}")

        return {
            "layer": layer,
            "section": section,
            "html": new_section_html,
            "css": new_section_css,
            "state": state.to_dict(),
        }

    # ------------------------------------------------------------------ #
    # final
    # ------------------------------------------------------------------ #
    @classmethod
    def _final_payload(cls, state: UpdateState) -> Dict[str, Any]:
        final_html = state.new_html or state.current_html
        final_css = state.new_css or state.current_css
        return {
            "html": final_html,
            "css": final_css,
            "state": state.to_dict(),
            "done": True,
        }

    # ------------------------------------------------------------------ #
    # main
    # ------------------------------------------------------------------ #
    @classmethod
    async def generate(
        cls,
        *,
        provider: Any,
        request: CoreEngineLibLlmAgentsUpdateRequest,
        user: Optional[dict] = None,
    ) -> Dict[str, Any]:
        """Dispatch by request.stage. Returns a plain dict for the route."""
        state = cls._load_state(request)

        # Pull the dialog into the state before any stage.
        cls._seed_history(state, request)
        stage = (request.stage or "next").strip().lower()

        # ---- brief ----
        if stage == "brief":
            return await cls._stage_brief(provider, request, state)

        # ---- explicit layers (HTTP callers) ----
        if stage == LAYER_STYLES:
            if not state.current_html:
                raise ValueError("styles: current_html пуст — передайте страницу")
            state.layers = state.layers or [LAYER_STYLES]
            return await cls._stage_styles(provider, request, state)

        if stage in SECTION_LAYERS:
            if not request.section:
                raise ValueError(f"{stage}: не указана секция")
            if not state.current_html:
                raise ValueError(f"{stage}: current_html пуст — передайте страницу")
            state.layers = state.layers or [stage]
            if request.section not in state.sections:
                state.sections.append(request.section)
            state.section_status.setdefault(
                f"{stage}{STEP_SEP}{request.section}", "pending"
            )
            return await cls._stage_section_layer(
                provider, request, state, stage, request.section
            )

        # ---- detect (named "detect" here, "base" in the dispatcher) ----
        if stage in ("detect", "base"):
            if not state.brief_ready and stage == "detect":
                state.brief_ready = True
            if not state.current_html:
                raise ValueError("detect: current_html пуст — передайте страницу")
            return await cls._stage_detect(provider, request, state)

        # ---- one step of the queue ----
        if stage in ("next", "section"):
            if not state.brief_ready:
                if stage == "next":
                    return await cls._stage_brief(provider, request, state)
                state.brief_ready = True
            if not state.detect_done:
                return await cls._stage_detect(provider, request, state)

            step = cls._resolve_step(request, state)
            if step is None:
                if stage == "section":
                    raise ValueError("section: очередь шагов исчерпана")
                return cls._final_payload(state)

            layer, section = cls._split_step(step)
            if layer == LAYER_STYLES:
                return await cls._stage_styles(provider, request, state)
            return await cls._stage_section_layer(
                provider, request, state, layer, section
            )

        if stage == "done":
            return cls._final_payload(state)

        raise ValueError(f"Неизвестный stage: {request.stage}")
