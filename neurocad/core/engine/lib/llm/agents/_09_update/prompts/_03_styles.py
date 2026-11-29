# core/engine/lib/llm/agents/_09_update/prompts/_03_styles.py

"""Styles-stage prompt for _09_update: rewrite the global page CSS.

One step, whole page. The model receives the current page CSS and
the user's request, and returns the NEW full page CSS:

    {"css": ".hero { ... } .features { ... } ..."}

Rules baked into the prompt:
  - the model returns the WHOLE page CSS (replace, not append);
  - all existing selectors and rules that the user did not ask to
    change must be preserved;
  - the change may be:
      * a palette change (background, text, accent colours);
      * a font change (family, size scale, weights);
      * spacing / radius / shadow scale;
  - NO inline styles, NO <style> tags in the output — only CSS;
  - NO :root / body / html / * selectors — the page CSS is
    namespaced by section classes;
  - `@keyframes` / `@media` are allowed;
  - the output is validated by the service (length, forbidden
    patterns) — see effects.validate_styles_payload.
"""


class CoreEngineLibLlmAgentsUpdatePromptsStyles:
    """Stage 3 (styles): rewrite the global page CSS."""

    @classmethod
    def build(
        cls,
        user_prompt: str = "",
        current_css: str = "",
        current_html: str = "",
    ) -> str:
        current_css_block = (current_css or "").strip() or "(пусто)"
        current_html_block = (current_html or "").strip()
        if len(current_html_block) > 3000:
            current_html_block = current_html_block[:3000] + "\n... (truncated)"
        if not current_html_block:
            current_html_block = "(пусто)"

        request_text = (user_prompt or "").strip() or "(без уточнений)"

        return f"""
Ты — эксперт по CSS для конструктора NeuroCad. Пользователь просит изменить оформление существующей страницы (палитра, шрифты, отступы, скругления). Твоя задача — переписать ГЛОБАЛЬНЫЙ CSS страницы.

ЗАПРОС ПОЛЬЗОВАТЕЛЯ:
«{request_text}»

ТЕКУЩИЙ CSS СТРАНИЦЫ:
```css
{current_css_block}
```

ТЕКУЩИЙ HTML (фрагмент, для контекста — какие классы есть на странице):
```html
{current_html_block}
```

ТВОЯ ЗАДАЧА:

1. Понять, что именно просит пользователь (палитра / шрифт / отступы / скругления).
2. Переписать CSS страницы так, чтобы:
   - запрос пользователя был выполнен;
   - ВСЁ остальное (что не просили менять) осталось как было;
   - существующие селекторы и правила сохранились.
3. Вернуть ПОЛНЫЙ новый CSS (replace, не append).

ФОРМАТ ОТВЕТА — ТОЛЬКО ВАЛИДНЫЙ JSON:
{{
  "css": ".hero {{ ... }} .features {{ ... }} ..."
}}

КРИТИЧЕСКИ ВАЖНЫЕ ПРАВИЛА:

- ПОЛНЫЙ CSS (САМОЕ ВАЖНОЕ):
  - Верни ВЕСЬ CSS страницы, а не только изменённые правила.
  - Всё, что не меняется — скопируй как есть, СИМВОЛ В СИМВОЛ.
  - Ответ должен быть НЕ КОРОЧЕ входного CSS. Если вход 20000
    символов — ответ тоже около 20000. Короткий ответ = ОШИБКА.
  - Не сокращай, не упрощай, не удаляй «неиспользуемые» правила.
  - Не переформатируй: отступы, пробелы и порядок — как во входе.

- СОХРАНЕНИЕ СТРУКТУРЫ:
  - Сохраняй все существующие селекторы и правила.
  - Не удаляй правила, которые не просили удалить.
  - Порядок правил можно менять только если это явно нужно.

- ПАЛИТРА:
  - Если просят «темнее / светлее» — меняй фоны и цвета текста.
  - Если просят «другой цвет» — меняй акцентный цвет.
  - Используй консистентные оттенки (не 5 разных синих).

- ШРИФТЫ:
  - Если просят «другой шрифт» — меняй font-family.
  - Если просят «крупнее / мельче» — меняй font-size.
  - Шкала размеров должна оставаться консистентной.

- ОТСТУПЫ / СКРУГЛЕНИЯ:
  - Если просят «больше воздуха» — увеличивай padding / margin.
  - Если просят «скруглить» — увеличивай border-radius.

- ЗАПРЕЩЕНО:
  - inline-стили (style="...")
  - <style> внутри ответа
  - селекторы :root / body / html / * — CSS namespaced по секциям
  - комментарии /* ... */ в CSS
  - @import
  - url(...) на внешние ресурсы (кроме data: для SVG-фонов — можно)

- РАЗРЕШЕНО:
  - @keyframes
  - @media (max-width: 768px)
  - CSS-переменные (--color-, --font-, --radius-*) — если они уже есть в current_css, используй их

- СЕЛЕКТОРЫ:
  - Каждый селектор должен начинаться с класса секции (.hero, .features, .footer) или быть .section.
  - Если правишь глобальный цвет — сделай это через классы секций, а не через body.

ПРИМЕРЫ:

- Запрос: «сделай страницу темнее»
  Действие: заменить светлые фоны на тёмные, цвета текста на светлые. Сохранить все селекторы.

- Запрос: «поменяй шрифт на другой»
  Действие: заменить font-family у всех секций. Сохранить размеры, веса, line-height.

- Запрос: «сделай больше воздуха»
  Действие: увеличить padding секций и gap в сетках. Сохранить размеры шрифтов.

- Запрос: «скругли всё»
  Действие: увеличить border-radius у карточек и кнопок. Сохранить тени и цвета.

Верни ОДИН JSON-объект. Начни с {{ и закончи }}.
"""