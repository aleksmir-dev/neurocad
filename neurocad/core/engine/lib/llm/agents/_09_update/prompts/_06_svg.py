# core/engine/lib/llm/agents/_09_update/prompts/_06_svg.py

"""SVG-stage prompt for _09_update: replace placeholder images with SVG.

One section per call. The model receives the section HTML and the
user's request and returns the updated section HTML where
placeholder images (<img src="…"> pointing at placeholders,
external photos, empty divs) are replaced with inline, hand-written
<svg> illustrations:

    {"html": "<section>...</section>"}

Rules baked into the prompt:
  - every replacement must be a real inline <svg> (viewBox,
    width/height or aspect-ratio via CSS class);
  - the SVG must live inside the section — no external requests;
  - colours should come from the page palette (currentColor where
    possible) so the illustration matches the theme;
  - structure and classes of the rest of the section stay intact;
  - if the section has no images at all, return it unchanged.
"""


class CoreEngineLibLlmAgentsUpdatePromptsSvg:
    """Stage 6 (svg): replace placeholder images with inline SVG."""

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
Ты — иллюстратор для конструктора сайтов NeuroCad. Ты заменяешь placeholder-картинки на встроенные SVG в ОДНОЙ секции.

СЕКЦИЯ: {section_name}
ЗАПРОС ПОЛЬЗОВАТЕЛЯ:
«{request_text}»

ТЕКУЩИЙ HTML СЕКЦИИ:
```html
{html_block}
```

ТВОЯ ЗАДАЧА:

1. Найти в секции «{section_name}» картинки-заглушки: <img src="..."> с placeholder/ внешним URL, пустые контейнеры под изображение.
2. Заменить их на аккуратные встроенные <svg>-иллюстрации по теме секции.
3. Вернуть ПОЛНЫЙ HTML секции — с корневым тегом и классом {section_name}.

ФОРМАТ ОТВЕТА — ТОЛЬКО ВАЛИДНЫЙ JSON:
{{
  "html": "<section class=\\"{section_name}\\">...</section>"
}}

КРИТИЧЕСКИ ВАЖНЫЕ ПРАВИЛА:

- SVG:
  - Только inline <svg> ... </svg>, написанный вручную в ответе.
  - Обязателен viewBox (например viewBox="0 0 480 360").
  - Задавай width/height или сохраняй класс контейнера для адаптивности.
  - Используй currentColor и 2–3 акцентных цвета — без «радуги».
  - Иллюстрация должна быть геометричной и минималистичной: фигуры, линии, скруглённые прямоугольники, градиенты (linearGradient с уникальным id).

- СОХРАНЕНИЕ:
  - Теги, классы и вложенность остальной части секции не меняй.
  - Тексты не переписывай.
  - id для <defs> делай уникальными с префиксом {section_name}-, чтобы не конфликтовать с другими секциями.

- ЗАПРЕЩЕНО:
  - внешние ресурсы: url(...), <image href="http...">, <use href="...">;
  - <script> внутри SVG и inline-обработчики;
  - inline-стили (style="...") на элементах;
  - теги <style> и <script>;
  - Markdown и обёртка ```html ... ```.

- Если в секции нет картинок — верни HTML без изменений.

Верни ОДИН JSON-объект. Начни с {{ и закончи }}.
"""
