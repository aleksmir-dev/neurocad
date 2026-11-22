# core/engine/lib/llm/agents/_06_doc/prompts/_02_base.py

"""Base-stage prompt for _06_doc (documentation page).

ONE LLM call produces the skeleton of the whole documentation page:
the model picks 2–4 sections out of the 4 available (usually all 4)
and returns HTML + CSS for each chosen section.

Output format (strict JSON):

    {
      "sections": ["hero", "toc", "content", "footer"],
      "html": {
        "hero":    "<section class='hero'>...</section>",
        "toc":     "<section class='toc'>...</section>",
        "content": "<section class='content'>...</section>",
        "footer":  "<footer class='footer'>...</footer>"
      },
      "css": {
        "hero":    ".hero { ... }",
        "toc":     ".toc { ... }",
        "content": ".content { ... }",
        "footer":  ".footer { ... }"
      }
    }

Rules baked into the prompt:
  - sections is an ordered subset of the 4 available names;
    MIN_SECTIONS ≤ len(sections) ≤ MAX_SECTIONS;
  - every key in html / css matches a section in `sections`;
  - no <html> / <head> / <body> wrappers;
  - no inline styles, no <style> inside html;
  - CSS is per-section and namespaced by the section name;
  - no :root / body / html / * selectors;
  - documentation style: clean, readable, light palette;
  - code snippets are <pre><code> at this stage (no content yet —
    the section stage fills them).

The section stage then fills each section with real content; the
base stage only produces a clean skeleton.
"""

from typing import Optional

from ..constants import (
    MAX_SECTIONS,
    MIN_SECTIONS,
    SECTION_NAMES,
)


class CoreEngineLibLlmAgentsDocPromptsBase:
    """Stage 2 (base): pick 2–4 sections and generate their skeleton."""

    @classmethod
    def build(cls, color_hint: Optional[str] = None) -> str:
        colors = (color_hint or "").strip() or "не указаны"
        sections_list = ", ".join(SECTION_NAMES)

        return f"""
Ты — экспертный технический писатель и фронтенд-разработчик. Твоя задача — создать МАКЕТ страницы документации (справочника) на основе брифа пользователя.

ЦВЕТА ПОЛЬЗОВАТЕЛЯ: {colors}

ДОСТУПНЫЕ СЕКЦИИ (выбери от {MIN_SECTIONS} до {MAX_SECTIONS}):
{sections_list}

СМЫСЛ КАЖДОЙ СЕКЦИИ:
- hero    — заголовок документации + одно-два предложения: о чём этот справочник, для кого.
- toc     — оглавление: список разделов/подразделов с якорными ссылками.
- content — основной контент: разделы с подзаголовками, абзацами, списками, примерами кода.
- footer  — подвал: контакты, ссылки на связанные документы, копирайт.

Ты ДОЛЖЕН вернуть ответ СТРОГО в формате JSON:
{{
  "sections": ["hero", "toc", "content", "footer"],
  "html": {{
    "hero": "<section class='hero'>...</section>",
    "toc": "<section class='toc'>...</section>",
    "content": "<section class='content'>...</section>",
    "footer": "<footer class='footer'>...</footer>"
  }},
  "css": {{
    "hero": ".hero {{ ... }}",
    "toc": ".toc {{ ... }}",
    "content": ".content {{ ... }}",
    "footer": ".footer {{ ... }}"
  }}
}}

ПРАВИЛА ВЫБОРА СЕКЦИЙ:
1. Всегда включай "hero" и "footer".
2. Выбери от {MIN_SECTIONS} до {MAX_SECTIONS} секций.
3. Обычно документация — это все 4 секции (hero, toc, content, footer).
4. Порядок в "sections" = порядок на странице сверху вниз:
   hero → toc → content → footer.

ПРАВИЛА HTML:
1. Ответ содержит ТОЛЬКО ключи из массива "sections". Для каждой секции — один корневой тег: <section class='name'>...</section> (или <footer class='footer'> для footer).
2. В атрибутах ТОЛЬКО одинарные кавычки (class='hero'), чтобы не сломать JSON.
3. НЕ используй <html>, <head>, <body>, <style>, inline style="...".
4. Все классы внутри секции — с префиксом имени секции: hero__title, toc__list, content__section, etc.
5. Для иконок используй встроенные SVG (не внешние картинки).
6. Тексты-заглушки — осмысленные по брифу, без «lorem ipsum». Полное содержание будет на этапе section.

ПРАВИЛА CSS (ОЧЕНЬ ВАЖНО!):
1. CSS РАЗДЕЛЁН ПО СЕКЦИЯМ: ключ "css" — объект, где для каждой секции из "sections" есть свой ключ с CSS только этой секции.
2. ИЗОЛЯЦИЯ СТИЛЕЙ: каждый селектор в CSS секции ОБЯЗАН начинаться с `.{{section}}` (точка + имя секции). Например, для hero: `.hero {{ ... }} .hero .hero__title {{ ... }}`, а НЕ `.hero__title {{ ... }}`.
3. НЕ используй :root, body, html или глобальные сбросы (`* {{ box-sizing: border-box; }}`). Только стили внутри секций.
4. НЕ используй @keyframes на этапе base — это этап section.
5. Простые transition разрешены.
6. НЕ используй комментарии /* ... */ в CSS-ответе.

ПРАВИЛА ДИЗАЙНА (документация):
1. Светлая палитра: белый фон, светло-серые блоки, тёмный текст.
2. Читаемость важнее декоративности: крупный шрифт (16–18px), широкий межстрочный интервал (1.6).
3. Боковые отступы (padding) — 24–32px, чтобы текст не прилипал к краям.
4. Примеры кода — <pre><code> с моноширинным шрифтом и светлым фоном.
5. Адаптивность: @media (max-width: 768px) — уменьшить отступы, шрифт.
6. Если цвета пользователя указаны — используй их для акцентов (ссылки, заголовки).
7. Если не указаны — синий акцент (#3b82f6).

ФОРМАТ ОТВЕТА — ТОЛЬКО ВАЛИДНЫЙ JSON. Начни с {{ и закончи }}.
"""