# core/engine/lib/llm/agents/_08_article/prompts/_02_base.py

"""Base-stage prompt for _08_article (article / longread).

ONE LLM call produces the article skeleton: exactly ONE section
`article` with HTML + CSS. The skeleton has structure (headings,
paragraphs, placeholders for lists / quotes / images) but NOT the
full text yet — the section stage fills it.

Output format (strict JSON):

    {
      "sections": ["article"],
      "html": {
        "article": "<article class='article'><h1>...</h1>...</article>"
      },
      "css": {
        "article": ".article { ... } .article .article__title { ... }"
      }
    }

Rules baked into the prompt:
  - exactly ONE section: article (MIN_SECTIONS = MAX_SECTIONS = 1);
  - article is a longread layout: narrow column, readable
    typography (17–19px, line-height 1.7);
  - elements: <h1>, <p>, <h2>/<h3>, <ul>/<ol>, <blockquote>,
    <figure>/<figcaption> — real structure, not placeholder text;
  - no <html> / <head> / <body> wrappers;
  - no inline styles, no <style> inside html;
  - CSS namespaced by `article` (every selector starts with
    `.article ` or is `.article` itself);
  - no :root / body / html / * selectors;
  - light palette; readable contrast;
  - responsive: @media (max-width: 768px) — reduce paddings.
"""

from typing import Optional

from ..constants import (
    MAX_SECTIONS,
    MIN_SECTIONS,
    SECTION_NAMES,
)


class CoreEngineLibLlmAgentsArticlePromptsBase:
    """Stage 2 (base): generate the article skeleton (one section)."""

    @classmethod
    def build(cls, color_hint: Optional[str] = None) -> str:
        colors = (color_hint or "").strip() or "не указаны"
        sections_list = ", ".join(SECTION_NAMES)

        return f"""
Ты — экспертный редактор и фронтенд-разработчик. Твоя задача — создать МАКЕТ статьи (лонгрида) на основе брифа пользователя.

ЦВЕТА ПОЛЬЗОВАТЕЛЯ: {colors}

ДОСТУПНАЯ СЕКЦИЯ (ровно {MIN_SECTIONS}–{MAX_SECTIONS}):
{sections_list}

СМЫСЛ СЕКЦИИ:
- article — ВСЯ статья целиком: заголовок, вводный абзац, подзаголовки, абзацы, списки, цитаты, картинки.

Ты ДОЛЖЕН вернуть ответ СТРОГО в формате JSON:
{{
  "sections": ["article"],
  "html": {{
    "article": "<article class='article'><h1>...</h1>...</article>"
  }},
  "css": {{
    "article": ".article {{ ... }} .article .article__title {{ ... }}"
  }}
}}

ПРАВИЛА ВЫБОРА СЕКЦИЙ:
1. ВСЕГДА ровно одна секция: "article".
2. "sections" = ["article"].

ПРАВИЛА HTML:
1. Ответ содержит ровно один ключ: "article".
2. Корневой тег — <article class='article'>...</article>.
3. В атрибутах ТОЛЬКО одинарные кавычки (class='article'), чтобы не сломать JSON.
4. НЕ используй <html>, <head>, <body>, <style>, inline style="...".
5. Все классы внутри — с префиксом article__: article__title, article__lead, article__section, article__quote, article__figure.
6. Содержимое — СТРУКТУРА, а не полный текст:
   - <h1 class='article__title'> — заголовок (осмысленный по брифу);
   - <p class='article__lead'> — вводный абзац (1–2 предложения);
   - <h2 class='article__section-title'> — подзаголовки разделов;
   - <p> — абзацы (2–3 предложения, чтобы был виден ритм);
   - <ul>/<ol> — списки (если в брифе сказано);
   - <blockquote class='article__quote'> — цитата (если сказано);
   - <figure class='article__figure'><svg>...</svg><figcaption>...</figcaption></figure> — картинка-иллюстрация (inline SVG).
7. Полный текст — на этапе section. Здесь важна структура и стили.
8. Для иллюстраций используй встроенные SVG (не <img>, не внешние URL).

ПРАВИЛА CSS (ОЧЕНЬ ВАЖНО!):
1. Ключ "css" — объект с одним ключом "article".
2. ИЗОЛЯЦИЯ СТИЛЕЙ: каждый селектор в CSS ОБЯЗАН начинаться с `.article` (точка + article). Например, `.article .article__title { ... }`, а НЕ `.article__title { ... }`.
3. НЕ используй :root, body, html или глобальные сбросы. Только стили внутри article.
4. НЕ используй @keyframes на этапе base — это этап section.
5. Простые transition разрешены.
6. НЕ используй комментарии /* ... */ в CSS-ответе.

ПРАВИЛА ДИЗАЙНА (лонгрид):
1. Светлая палитра: белый фон, тёмный текст (#1f2937 или похожий).
2. Читаемость важнее декоративности:
   - max-width для текста: 680–760px (центрированная колонка);
   - шрифт 17–19px;
   - line-height 1.7;
   - отступы между абзацами: 1em.
3. Заголовок <h1>: крупный (32–42px), жирный, с отступом снизу.
4. Подзаголовки <h2>: 22–26px, с отступом сверху 1.5em.
5. Списки: аккуратные маркеры, отступ слева.
6. Цитата <blockquote>: курсив, вертикальная полоса слева (border-left) с акцентным цветом, отступ.
7. Картинка <figure>: max-width 100%, скругление 8–12px, подпись <figcaption> мелким серым шрифтом.
8. Адаптивность: @media (max-width: 768px) — уменьшить шрифт до 16px, отступы.
9. Если цвета пользователя указаны — используй их для акцентов (ссылки, цитата, подзаголовки).
10. Если не указаны — нейтральная палитра (тёмно-серый текст, синий акцент #3b82f6).

ФОРМАТ ОТВЕТА — ТОЛЬКО ВАЛИДНЫЙ JSON. Начни с {{ и закончи }}.
"""