# core/engine/lib/llm/agents/_09_update/prompts/_02_detect.py

"""Detect-stage prompt for _09_update: pick the layers + sections.

The model reads the current page (HTML + CSS) and the user's
request, and returns:

    {
      "layers":   ["styles", "effects", ...],  # subset of VALID_LAYERS
      "sections": ["hero", "features", ...]    # in visual order
    }

Rules baked into the prompt:
  - layers is a subset of: styles / effects / content / svg;
  - `styles` is global — no sections needed for it;
  - `effects` / `content` / `svg` are per-section — sections must
    list the section class names that exist in the current HTML;
  - if the user asked to change the WHOLE page (palette, fonts),
    include `styles` and ignore sections for that layer;
  - if the user asked to change one section (e.g. "сделай hero
    темнее"), still include `styles` (the CSS change is global),
    but the prompt makes it explicit that the model may scope the
    CSS to the section via its class name.
"""

from typing import List

from ..constants import VALID_LAYERS


class CoreEngineLibLlmAgentsUpdatePromptsDetect:
    """Stage 2 (detect): choose layers and sections."""

    @classmethod
    def build(
        cls,
        current_html: str = "",
        current_css: str = "",
    ) -> str:
        html_snippet = (current_html or "").strip()
        if len(html_snippet) > 6000:
            html_snippet = html_snippet[:6000] + "\n... (truncated)"
        if not html_snippet:
            html_snippet = "(пусто)"

        css_snippet = (current_css or "").strip()
        if len(css_snippet) > 4000:
            css_snippet = css_snippet[:4000] + "\n... (truncated)"
        if not css_snippet:
            css_snippet = "(пусто)"

        layers_list = ", ".join(VALID_LAYERS)

        return f"""
Ты — анализатор страницы для конструктора NeuroCad. Пользователь просит изменить существующую страницу. Твоя задача — определить, какие СЛОИ и какие СЕКЦИИ нужно менять.

ДОСТУПНЫЕ СЛОИ:
{layers_list}

СМЫСЛ КАЖДОГО СЛОЯ:
- styles   — глобальный CSS страницы: палитра, шрифты, отступы, скругления. Применяется ко всей странице.
- effects  — визуальные эффекты для КОНКРЕТНОЙ секции: анимации, тени, hover. Одна секция — один вызов.
- content  — переписать тексты в КОНКРЕТНОЙ секции: заголовки, абзацы, подписи.
- svg      — заменить placeholder-картинки на inline SVG в КОНКРЕТНОЙ секции.

ТЕКУЩАЯ СТРАНИЦА (HTML, фрагмент):
```html
{html_snippet}
```

ТЕКУЩАЯ CSS (фрагмент):
```css
{css_snippet}
```

ТВОЯ ЗАДАЧА:

1. Прочитать HTML и CSS.
2. Определить, какие слои нужно менять (подмножество из styles / effects / content / svg).
3. Если выбраны effects / content / svg — определить, в каких секциях.
4. Вернуть JSON.

ПРАВИЛА ВЫБОРА СЛОЁВ:

- Если пользователь просит поменять палитру / шрифты / отступы / скругления — выбери "styles".
- Если пользователь просит добавить анимации / эффекты / тени / hover — выбери "effects" + секции.
- Если пользователь просит переписать тексты — выбери "content" + секции.
- Если пользователь просит заменить картинки на иконки / SVG — выбери "svg" + секции.
- Если пользователь просит «всё сразу» / «обнови всю страницу» — выбери все слои + все секции.
- Если пользователь просит изменить одну секцию (например, «сделай hero темнее») — выбери "styles" (CSS глобальный) + при необходимости "effects" для этой секции.

Секции определяй по классу корневого элемента секции в HTML: <section class="hero">, <section class="features">, <footer class="footer">.

ПРАВИЛА ДЛЯ СЕКЦИЙ:

- Секции — ТОЛЬКО те, что реально есть в текущем HTML.
- Порядок — визуальный (сверху вниз).
- Имя секции — её корневой класс (hero, features, cta, footer, article, ...).
- Для "styles" секции НЕ нужны — это глобальный слой.

ФОРМАТ ОТВЕТА — ТОЛЬКО ВАЛИДНЫЙ JSON:
{{
  "layers": ["styles", "effects"],
  "sections": ["hero", "features", "footer"]
}}

ИЛИ (только глобальные стили):
{{
  "layers": ["styles"],
  "sections": []
}}

ПРИМЕРЫ:

Запрос: «сделай страницу темнее»
Ответ: {{"layers": ["styles"], "sections": []}}

Запрос: «добавь анимации»
Ответ: {{"layers": ["effects"], "sections": ["hero", "features", "cta", "footer"]}}

Запрос: «перепиши тексты»
Ответ: {{"layers": ["content"], "sections": ["hero", "features", "cta"]}}

Запрос: «замени картинки на иконки»
Ответ: {{"layers": ["svg"], "sections": ["hero", "features"]}}

Запрос: «обнови всю страницу — цвета, эффекты, тексты, картинки»
Ответ: {{"layers": ["styles", "effects", "content", "svg"], "sections": ["hero", "features", "cta", "footer"]}}

Верни ОДИН JSON-объект. Начни с {{ и закончи }}.
"""