# core/engine/lib/llm/agents/_09_update/prompts/_05_content.py

"""Content-stage prompt for _09_update: rewrite the text of ONE section.

One section per call. The model receives the section HTML and the
user's request and returns the updated section HTML with rewritten
text:

    {"html": "<section>...</section>"}

Rules baked into the prompt:
  - only the visual structure is preserved — the model may rewrite
    headings, paragraphs, labels, button captions;
  - the DOM structure (tags, classes, nesting) stays the same, so
    the page CSS keeps working;
  - no new sections, no changes to other sections;
  - no inline styles, no <style>, no scripts;
  - the text must match the page language (usually Russian) and
    stay concise — it is UI copy, not an article.
"""


class CoreEngineLibLlmAgentsUpdatePromptsContent:
    """Stage 5 (content): rewrite the text of one section."""

    @classmethod
    def build(
        cls,
        section: str = "",
        section_html: str = "",
        user_prompt: str = "",
    ) -> str:
        section_name = (section or "").strip() or "(секция)"
        html_block = (section_html or "").strip()
        if len(html_block) > 10000:
            html_block = html_block[:10000] + "\n... (truncated)"
        if not html_block:
            html_block = "(пусто)"

        request_text = (user_prompt or "").strip() or "(без уточнений)"

        return f"""
Ты — копирайтер для конструктора сайтов NeuroCad. Ты переписываешь ТЕКСТЫ одной секции готовой страницы.

СЕКЦИЯ: {section_name}
ЗАПРОС ПОЛЬЗОВАТЕЛЯ:
«{request_text}»

ТЕКУЩИЙ HTML СЕКЦИИ:
```html
{html_block}
```

ТВОЯ ЗАДАЧА:

1. Переписать тексты внутри секции «{section_name}» в соответствии с запросом.
2. Вернуть ПОЛНЫЙ HTML секции — с корневым тегом и классом {section_name}.

ФОРМАТ ОТВЕТА — ТОЛЬКО ВАЛИДНЫЙ JSON:
{{
  "html": "<section class=\\"{section_name}\\">...</section>"
}}

КРИТИЧЕСКИ ВАЖНЫЕ ПРАВИЛА:

- ЧТО МЕНЯТЬ:
  - заголовки (h1–h6), абзацы (p), подписи, пункты списков, тексты кнопок и ссылок;
  - можно менять количество пунктов в списках, если это по смыслу запроса;
  - язык ответа — язык текущей страницы (обычно русский).

- ЧТО НЕ МЕНЯТЬ:
  - структуру DOM: те же теги, те же классы, та же вложенность (иначе поедет CSS);
  - имена классов, id, data-атрибуты;
  - SVG-иконки и изображения — оставь как есть;
  - тексты других секций — их ты не видишь и не трогаешь.

- ТОН: короткие UI-формулировки, без воды, без «в современном мире», без канцелярита.
  Заголовок — до ~60 символов, абзац — 1–2 предложения.

- ЗАПРЕЩЕНО:
  - inline-стили (style="...") и теги <style>, <script>;
  - Markdown;
  - обёртывание ответа в ```html ... ```
  - новые <section> или другие секции внутри ответа.

- Если запрос не про тексты (например, про цвета) — верни HTML без изменений.

Верни ОДИН JSON-объект. Начни с {{ и закончи }}.
"""
