# core/engine/lib/llm/agents/_09_update/prompts/_04_effects.py

"""Effects-stage prompt for _09_update: add visual effects to ONE section.

One section per call. The model receives the section HTML, its base
CSS (without the effects block) and a short list of effect hints,
and returns the updated section HTML plus the NEW effects CSS for
that section:

    {"html": "<section>...</section>", "css": ".hero { ... }"}

Rules baked into the prompt:
  - only the given section is touched — other sections are not seen;
  - the returned HTML is the WHOLE section (root tag included);
  - the CSS contains only new rules for this section;
  - class / keyframe names must be prefixed with fx-{section}- to
    avoid collisions with other sections (see constants.fx_name);
  - no inline styles, no <style> tags, no :root / body / html / * ;
  - prefers to keep the existing DOM structure and only add classes
    / wrappers where the effect needs them.
"""

from typing import List, Optional


class CoreEngineLibLlmAgentsUpdatePromptsEffects:
    """Stage 4 (effects): add visual effects to one section."""

    @classmethod
    def build(
        cls,
        section: str = "",
        section_html: str = "",
        base_css: str = "",
        user_prompt: str = "",
        effects: Optional[List[str]] = None,
        color_hint: Optional[str] = None,
    ) -> str:
        section_name = (section or "").strip() or "(секция)"
        html_block = (section_html or "").strip()
        if len(html_block) > 8000:
            html_block = html_block[:8000] + "\n... (truncated)"
        if not html_block:
            html_block = "(пусто)"

        css_block = (base_css or "").strip()
        if not css_block:
            css_block = "(пусто)"

        request_text = (user_prompt or "").strip() or "(без уточнений)"

        effects_list = [e for e in (effects or []) if e]
        effects_text = ", ".join(effects_list) if effects_list else "(на выбор)"

        color_line = ""
        if color_hint:
            color_line = f"\nЦВЕТОВАЯ ПОДСКАЗКА ПОЛЬЗОВАТЕЛЯ: {color_hint.strip()}\n"

        fx_prefix = f"fx-{section_name}"

        return f"""
Ты — эксперт по CSS-эффектам для конструктора NeuroCad. Ты обновляешь ОДНУ секцию существующей страницы.

СЕКЦИЯ: {section_name}
ЗАПРОС ПОЛЬЗОВАТЕЛЯ:
«{request_text}»
{color_line}
ТЕКУЩИЙ HTML СЕКЦИИ:
```html
{html_block}
```

ТЕКУЩИЙ CSS СЕКЦИИ (без эффектов):
```css
{css_block}
```

ПОДСКАЗКИ ПО ЭФФЕКТАМ (можно взять один или несколько, можно придумать свои):
{effects_text}

ТВОЯ ЗАДАЧА:

1. Добавить секции «{section_name}» подходящие визуальные эффекты: анимации появления, hover, тени, градиенты, переходы.
2. Вернуть ПОЛНЫЙ HTML этой секции (с корневым тегом) и ТОЛЬКО НОВЫЙ CSS для эффектов.

ФОРМАТ ОТВЕТА — ТОЛЬКО ВАЛИДНЫЙ JSON:
{{
  "html": "<section class=\\"{section_name}\\">...</section>",
  "css": ".{section_name} {{ ... }} .{section_name} .card {{ ... }}"
}}

КРИТИЧЕСКИ ВАЖНЫЕ ПРАВИЛА:

- ГРАНИЦЫ СЕКЦИИ:
  - Меняй ТОЛЬКО секцию «{section_name}». Других секций ты не видишь и не трогаешь.
  - Верни ВЕСЬ HTML секции: корневой тег с классом {section_name} и всё его содержимое.

- CSS:
  - Возвращай ТОЛЬКО новые правила эффектов, не копируй весь CSS секции.
  - Каждый селектор начинается с .{section_name} (или вложенного класса внутри неё).
  - Классы и @keyframes именуй с префиксом {fx_prefix}-, например .{fx_prefix}-pulse, @keyframes {fx_prefix}-fade-in.
  - Hover / focus — только через селекторы внутри секции.
  - Анимации должны быть мягкими (0.15–0.6s), без резких скачков и бесконечного мигания, если об этом не просили.
  - Обязательно учитывай prefers-reduced-motion: отключай анимации в @media (prefers-reduced-motion: reduce).

- HTML:
  - Сохраняй структуру и текст, если об эффектах просят не переписывать контент.
  - Не добавляй inline-стили и не вставляй <style>.

- ЗАПРЕЩЕНО:
  - селекторы :root / body / html / *
  - @import и url(...) на внешние ресурсы (можно data: для SVG-фонов)
  - комментарии /* ... */

Верни ОДИН JSON-объект. Начни с {{ и закончи }}.
"""
