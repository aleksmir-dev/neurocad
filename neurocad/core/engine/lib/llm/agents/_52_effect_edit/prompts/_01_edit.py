# core/engine/lib/llm/agents/_52_effect_edit/prompts/_01_edit.py

"""Prompt for the _52_effect_edit agent: edit an existing CSS effect.

One LLM call → JSON {css, new_id?, new_label?}.
The model receives the current CSS of the effect and the user's
request, and returns the NEW full CSS for the same effect.

If the edit changes the MEANING of the effect (e.g. "звёзды" →
"радуга"), the model may propose new_id / new_label. Otherwise both
are omitted (in-place edit).
"""

from __future__ import annotations

from typing import List, Optional

from ..constants import (
    FORBIDDEN_PROPERTIES,
    FORBIDDEN_SELECTORS,
    MAX_CSS_LEN,
    MAX_LABEL_LEN,
    MAX_EXISTING_IDS_IN_PROMPT,
)


class CoreEngineLibLlmAgentsEffectEditPromptsEdit:
    """Prompt: edit an existing CSS effect."""

    @classmethod
    def build(
        cls,
        message: str = "",
        effect_id: str = "",
        effect_css: str = "",
        effect_label: Optional[str] = None,
        existing_effect_ids: Optional[List[str]] = None,
    ) -> str:
        user_message = (message or "").strip() or "(пусто)"
        current_css = (effect_css or "").strip() or "(пусто)"
        current_label = (effect_label or "").strip() or "(без названия)"

        # List of other ids (excluding the current one) — limited.
        other_ids = [
            str(x).strip()
            for x in (existing_effect_ids or [])
            if isinstance(x, (str, int)) and str(x).strip() and str(x).strip() != effect_id
        ]
        other_ids = other_ids[:MAX_EXISTING_IDS_IN_PROMPT]
        other_str = ", ".join(other_ids) if other_ids else "(нет)"

        forbidden_selectors = ", ".join(FORBIDDEN_SELECTORS)
        forbidden_props = ", ".join(FORBIDDEN_PROPERTIES)

        return f"""Ты — дизайнер CSS-эффектов для конструктора NeuroCad.

Пользователь РЕДАКТИРУЕТ существующий эффект и просит его изменить.

ТЕКУЩИЙ ЭФФЕКТ:
- id:    {effect_id}
- label: {current_label}
- css:
{current_css}

ЗАПРОС ПОЛЬЗОВАТЕЛЯ:
{user_message}

ДРУГИЕ ЗАНЯТЫЕ id (не используй их, если предлагаешь rename):
{other_str}

ЧТО ВЕРНУТЬ:
1. Новый ПОЛНЫЙ CSS эффекта (заменяет старый). Сохрани id в селекторе,
   если не делаешь rename.
2. Если правка МЕНЯЕТ СМЫСЛ эффекта (например, «звёзды» → «радуга»),
   предложи новый id и label. Иначе оставь new_id / new_label пустыми
   (in-place edit).

ФОРМАТ ОТВЕТА — ТОЛЬКО ВАЛИДНЫЙ JSON:
{{
  "css": ".core-engine-lib-word-blocks .fx-<id> {{ ... }}",
  "new_id": null,
  "new_label": null
}}

ИЛИ (если rename):
{{
  "css": ".core-engine-lib-word-blocks .fx-<new-id> {{ ... }}",
  "new_id": "fx-new-slug",
  "new_label": "Новое название"
}}

ТРЕБОВАНИЯ:
1. "css" — обязательное. Только CSS, без комментариев /* ... */.
   Селектор эффекта начинается с ".core-engine-lib-word-blocks .fx-<id>".
   Длина ≤ {MAX_CSS_LEN} символов.
2. "new_id" — опционально. Если указано, должно совпадать с
   ^fx-[a-z0-9][a-z0-9-]{{0,63}}$ и НЕ быть из списка других занятых.
3. "new_label" — опционально, до {MAX_LABEL_LEN} символов.
4. Сохраняй структуру CSS: если это анимация — оставь @keyframes;
   если тень — оставь box-shadow. Меняй только то, что просят.
5. НЕ добавляй HTML.

ЗАПРЕЩЕНО:
- Трогать селекторы: {forbidden_selectors}.
- Менять layout-свойства: {forbidden_props}.
- Использовать JS, url(...), expression(...), behavior(...).
- Ссылаться на внешние ресурсы.

ПРИМЕРЫ:

1) in-place edit (не меняет смысл):
Запрос: «сделай тень сильнее»
Ответ:
{{"css": ".core-engine-lib-word-blocks .fx-shadow-top-n {{ box-shadow: 0 12px 32px rgba(0,0,0,0.25); }}", "new_id": null, "new_label": null}}

2) rename (меняет смысл):
Запрос: «сделай вместо звёзд радугу»
Ответ:
{{"css": ".core-engine-lib-word-blocks .fx-rainbow {{ background: linear-gradient(90deg, red, orange, yellow, green, blue, indigo, violet); }}", "new_id": "fx-rainbow", "new_label": "Радуга"}}

3) не понял — верни старый CSS:
Ответ:
{{"css": "<текущий css без изменений>", "new_id": null, "new_label": null}}

Верни ОДИН JSON-объект. Начни с {{ и закончи }}. Без markdown-обёрток.
"""