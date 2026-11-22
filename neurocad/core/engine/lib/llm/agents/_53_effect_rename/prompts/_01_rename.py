# core/engine/lib/llm/agents/_53_effect_rename/prompts/_01_rename.py

"""Prompt for the _53_effect_rename agent: propose a NEW label and
SVG miniature for an existing effect. The id and CSS are NOT changed.

Used when the user clicks the "pencil" (rename) button on an active
effect block. The model looks at the current CSS and proposes:

    - a new label         (short Russian name);
    - a new SVG miniature (24x24 icon that reflects the effect).

The `id` and the CSS are intentionally left alone: the effect keeps
its class `.fx-<id>` and its .css file. Only the human-readable name
in the palette and the icon are updated.

Response shape (strict JSON):

    {
      "new_label": "Короткое название",
      "new_media": "<svg viewBox='0 0 24 24'>...</svg>"
    }
"""

from __future__ import annotations

from typing import List, Optional

from ..constants import MAX_LABEL_LEN


class CoreEngineLibLlmAgentsEffectRenamePromptsRename:
    """Prompt: propose a new label + SVG icon for an effect."""

    @classmethod
    def build(
        cls,
        message: str = "",
        effect_id: str = "",
        effect_css: str = "",
        effect_label: Optional[str] = None,
        existing_effect_ids: Optional[List[str]] = None,
    ) -> str:
        current_css = (effect_css or "").strip() or "(пусто)"
        label_line = (
            f'Текущее название: "{effect_label}".'
            if effect_label
            else ""
        )
        user_hint = (message or "").strip()

        return f"""Ты — редактор названий CSS-эффектов для CMS NeuroCad.

Задача: придумать для эффекта НОВОЕ короткое русское название
(label) и НОВУЮ SVG-иконку (media) на основе того, что делает его
CSS.

ВАЖНО:
  - id эффекта НЕ меняется. Он остаётся `{effect_id}`.
  - CSS НЕ меняется. Он остаётся как есть — его вернёт клиент.
  - От тебя нужны РОВНО два поля: new_label и new_media.

СХЕМА ОТВЕТА — ТОЛЬКО ЭТОТ JSON, БЕЗ MARKDOWN, БЕЗ ПОЯСНЕНИЙ:

{{
  "new_label": "...",
  "new_media": "<svg viewBox='0 0 24 24'>...</svg>"
}}

КОНТЕКСТ:
  id эффекта (не меняется):  {effect_id}
  {label_line}

ПРАВИЛА ДЛЯ new_label:
1. Короткое название по-русски (до {MAX_LABEL_LEN} символов).
2. Отражает СУТЬ эффекта — что пользователь видит на экране.
3. Без кавычек, без лишних символов.

ПРАВИЛА ДЛЯ new_media (SVG-иконка):
4. viewBox ОБЯЗАТЕЛЬНО `0 0 24 24`. Атрибуты width и height НЕ указывай.
5. Иконка отражает ВИЗУАЛЬНУЮ СУТЬ CSS:
      радиальный градиент с кольцами → рисуем кольца;
      линейный диагональный градиент → рисуем диагональные полосы;
      тень → рисуем мягкую полосу тени;
      точки → рисуем точки.
6. Стиль — как в остальных эффектах: светло-серый фон `#f1f5f9`
   с закруглением `rx="3"`, узор — `#cbd5e1` или `#94a3b8`.
7. SVG должен быть валидным XML, ОДНОЙ СТРОКОЙ, без переводов
   строк внутри. Кавычки — двойные.

ПРИМЕР ОТВЕТА:

{{
  "new_label": "Тонкая штриховка медленно дрейфует",
  "new_media": "<svg viewBox=\\"0 0 24 24\\"><rect x=\\"2\\" y=\\"2\\" width=\\"20\\" height=\\"20\\" rx=\\"3\\" fill=\\"#f1f5f9\\"/><g stroke=\\"#cbd5e1\\" stroke-width=\\"1\\"><line x1=\\"2\\" y1=\\"8\\" x2=\\"22\\" y2=\\"4\\"/><line x1=\\"2\\" y1=\\"14\\" x2=\\"22\\" y2=\\"10\\"/><line x1=\\"2\\" y1=\\"20\\" x2=\\"22\\" y2=\\"16\\"/></g></svg>"
}}

ТЕКУЩИЙ CSS ЭФФЕКТА (только для анализа, НЕ переписывай):

{current_css}

{"ПОЖЕЛАНИЕ ПОЛЬЗОВАТЕЛЯ: " + user_hint if user_hint else ""}

ОТВЕТ — ТОЛЬКО JSON. Поля "new_label" и "new_media" обязательны.
"""