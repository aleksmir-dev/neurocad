# core/engine/lib/llm/agents/_51_effect/prompts/_01_create.py

"""Prompt for the _51_effect agent: generate a CSS effect draft.

One LLM call → JSON {id, label, css, media}.
If the user asks to refine (previous_draft) — improve the existing one.
If the id is already taken (existing_effect_ids) — ask the LLM to
pick another.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from ..constants import (
    FORBIDDEN_PROPERTIES,
    FORBIDDEN_SELECTORS,
    FX_CLASS_PREFIX,
    MAX_CSS_LEN,
    MAX_EXISTING_IDS_IN_PROMPT,
    MAX_ID_LEN,
    MAX_LABEL_LEN,
    MAX_MEDIA_LEN,
)


class CoreEngineLibLlmAgentsEffectPromptsCreate:
    """Prompt: generate / refine an effect draft."""

    @classmethod
    def build(
        cls,
        message: str = "",
        previous_draft: Optional[Dict[str, Any]] = None,
        existing_effect_ids: Optional[List[str]] = None,
    ) -> str:
        user_message = (message or "").strip() or "(пусто)"

        # List of taken ids — limited to avoid bloating the context.
        taken = list(existing_effect_ids or [])[:MAX_EXISTING_IDS_IN_PROMPT]
        taken_str = ", ".join(taken) if taken else "(нет)"

        # Previous draft (if refining).
        prev_block = ""
        if previous_draft:
            prev_id = previous_draft.get("id") or ""
            prev_label = previous_draft.get("label") or ""
            prev_css = previous_draft.get("css") or ""
            prev_media = previous_draft.get("media") or ""
            prev_block_lines = [
                "ПРЕДЫДУЩИЙ ЧЕРНОВИК (доработай его, сохрани id и label,",
                "если пользователь явно не просит переименовать):",
                f"  id:    {prev_id}",
                f"  label: {prev_label}",
                "  css:",
                prev_css,
            ]
            if prev_media:
                prev_block_lines.append("  media:")
                prev_block_lines.append(prev_media)
            prev_block = "\n".join(prev_block_lines)

        forbidden_selectors = ", ".join(FORBIDDEN_SELECTORS)
        forbidden_props = ", ".join(FORBIDDEN_PROPERTIES)

        lines = [
            "Ты — дизайнер CSS-эффектов для конструктора NeuroCad.",
            "",
            "ЗАПРОС ПОЛЬЗОВАТЕЛЯ:",
            user_message,
            "",
            "УЖЕ ЗАНЯТЫЕ id ЭФФЕКТОВ (не повторяй их):",
            taken_str,
            "",
        ]

        if prev_block:
            lines.extend([prev_block, ""])

        lines.extend([
            "ЧТО НУЖНО:",
            "Сгенерировать ОДИН CSS-эффект, который можно навесить на элемент",
            f"через класс .{FX_CLASS_PREFIX}<id>. Эффект — это визуальное",
            "украшение (анимация, свечение, тень, градиент, трансформация),",
            "а НЕ переверстка: не меняй размеры, отступы, позиционирование.",
            "",
            "ФОРМАТ ОТВЕТА — ТОЛЬКО ВАЛИДНЫЙ JSON:",
            "{",
            '  "id": "kebab-case-id",',
            '  "label": "Человекочитаемое имя",',
            '  "css": ".fx-<id> { ... }\\n@keyframes ... { ... }",',
            '  "media": "@media (prefers-reduced-motion: reduce) { ... }"',
            "}",
            "",
            "ТРЕБОВАНИЯ К ПОЛЯМ:",
            f"1. id — [a-z][a-z0-9-]*, длина ≤ {MAX_ID_LEN}, НЕ из списка занятых.",
            f"2. label — короткое имя (≤ {MAX_LABEL_LEN} символов), на русском.",
            f"3. css — валидный CSS, длина ≤ {MAX_CSS_LEN} символов.",
            f"   Главный селектор — .{FX_CLASS_PREFIX}<id>. Можно @keyframes.",
            "   Не используй !important без необходимости.",
            f"4. media — опционально (≤ {MAX_MEDIA_LEN} символов).",
            "   Если эффект анимационный — добавь prefers-reduced-motion.",
            "   Если эффект статический (тень/градиент) — media можно опустить (null).",
            "",
            "ЗАПРЕЩЕНО:",
            f"1. Трогать селекторы: {forbidden_selectors}.",
            f"2. Менять layout-свойства: {forbidden_props}.",
            "3. Использовать JS, url(...), expression(...), behavior(...).",
            "4. Ссылаться на внешние ресурсы (шрифты, картинки) — только CSS.",
            "",
            "ПРИМЕРЫ:",
            "",
            'Запрос: «пульсация»',
            "→ {",
            '  "id": "pulse",',
            '  "label": "Пульсация",',
            '  "css": ".fx-pulse { animation: fx-pulse 1.6s ease-in-out infinite; }\\n@keyframes fx-pulse { 0%, 100% { transform: scale(1); opacity: 1; } 50% { transform: scale(1.04); opacity: 0.85; } }",',
            '  "media": "@media (prefers-reduced-motion: reduce) { .fx-pulse { animation: none; } }"',
            "}",
            "",
            'Запрос: «неоновая тень»',
            "→ {",
            '  "id": "neon-glow",',
            '  "label": "Неоновое свечение",',
            '  "css": ".fx-neon-glow { box-shadow: 0 0 12px rgba(80, 200, 255, 0.8), 0 0 32px rgba(80, 200, 255, 0.5); transition: box-shadow 0.3s ease; }",',
            '  "media": null',
            "}",
            "",
            "Верни ОДИН JSON-объект. Начни с { и закончи }. Без markdown-обёрток.",
        ])
        return "\n".join(lines)