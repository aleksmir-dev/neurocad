# core/engine/lib/llm/agents/_06_doc/prompts/_03_section.py

"""Section-stage prompt for _06_doc (documentation page).

ONE LLM call per section. The base stage already produced a clean
skeleton (HTML + CSS with no real content, no images, no effects).
This stage fills ONE chosen section with:

  - real documentation content (headings, paragraphs, lists,
    code snippets, tables, notes);
  - inline SVG icons where needed (no external images);
  - visual effects (subtle animations, hover states) — kept
    minimal for documentation readability.

Output format (strict JSON):

    {
      "html": "<section class='content'>...</section>",
      "css":  ".content .fx-content-note { ... }"
    }

Rules baked into the prompt:
  - keep the root tag and all existing classes from the input;
  - no inline styles, no <style> inside html;
  - code blocks: <pre><code>...</code></pre>, escaped;
  - effects use the fx-{section}- naming convention;
  - every CSS selector starts with `.section` (isolation);
  - no :root / body / html / * selectors;
  - @keyframes names start with fx-{section}-;
  - subtle effects only (fade-in, hover-underline, soft shadow);
    no flashy animations — documentation must stay readable;
  - respect color_hint.
"""

from typing import List, Optional


class CoreEngineLibLlmAgentsDocPromptsSection:
    """Stage 3 (section): fill one documentation section."""

    @classmethod
    def build(
        cls,
        target_section: str,
        current_html: str = "",
        base_css: str = "",
        color_hint: Optional[str] = None,
        effects: Optional[List[str]] = None,
        seed: Optional[int] = None,
    ) -> str:
        html_context = (current_html or "").strip() or "(пусто)"
        css_context = (base_css or "").strip() or "(пусто)"

        picked = effects or []
        effects_list = (
            "\n".join(f"- {e}" for e in picked)
            if picked
            else "- (выбери сам 2–3 деликатных эффекта)"
        )

        color_block = ""
        if (color_hint or "").strip():
            color_block = f"""
ЦВЕТА ПОЛЬЗОВАТЕЛЯ (ОБЯЗАТЕЛЬНО СОБЛЮДАТЬ):
{color_hint.strip()}

ЖЁСТКИЙ ЗАПРЕТ НА ЦВЕТА:
- НЕ используй фиолетовый, сиреневый, пурпурный, лиловый.
- Конкретно запрещены hex: #a855f7, #7c3aed, #8b5cf6, #a78bfa,
  #c084fc, #9333ea, #6d28d9, #7e22ce, #d946ef, #e879f9.
- Если пользователь просит голубой/синий — используй: #22d3ee,
  #06b6d4, #67e8f9, #38bdf8, #0ea5e9, #0284c7, #4f6ef7.
"""

        return f"""
Ты — экспертный технический писатель и фронтенд-разработчик. Твоя задача — НАПОЛНИТЬ секцию «{target_section}» страницы документации: реальным текстом, примерами кода, SVG-иконками и деликатными эффектами.
{color_block}
Ты ДОЛЖЕН вернуть ответ СТРОГО в формате JSON:
{{
  "html": "<section class='{target_section}'>...</section>",
  "css": ".{target_section} .fx-{target_section}-name {{ ... }}"
}}

КОНТЕКСТ (НЕ ВКЛЮЧАЙ ЕГО В ОТВЕТ ЦЕЛИКОМ, только используй для понимания структуры и стилей):

Текущий HTML секции «{target_section}» (чистый скелет от этапа base, без реального контента):
{html_context}

Текущий БАЗОВЫЙ CSS секции «{target_section}» (только для справки, какие классы и свойства уже есть):
{css_context}

ЭФФЕКТЫ ДЛЯ ЭТОЙ ИТЕРАЦИИ (реализуй именно их):
{effects_list}

ЧТО ВЕРНУТЬ:
1. "html" — ПОЛНЫЙ HTML секции «{target_section}»:
   - СОХРАНИ существующий корневой тег и все классы из base;
   - наполни реальным осмысленным содержанием по брифу;
   - для мест, где нужна иконка, вставь встроенный <svg>
     (НЕ <img>, НЕ внешние URL);
   - добавь классы эффектов (fx-{target_section}-*) к нужным
     элементам;
   - тег должен быть один: <section class='{target_section}'>...</section>
     (или <footer> для footer).
2. "css" — ТОЛЬКО НОВЫЕ правила для секции «{target_section}».

ЧТО ИМЕННО НАПОЛНЯТЬ (по секциям):

Если target_section = "hero":
  - Заголовок <h1> — точное название документации.
  - Подзаголовок <p> — 1–2 предложения: о чём справочник, для кого.
  - Опционально: маленький бейдж версии или типа («API v2», «Руководство»).

Если target_section = "toc":
  - Список <ul><li><a href="#section-id">...</a></li></ul>.
  - Разделы соответствуют подзаголовкам в content.
  - Якорные ссылки: #intro, #install, #usage, #errors и т.п.
  - Опционально: короткое описание раздела рядом со ссылкой.

Если target_section = "content":
  - Несколько подразделов (<section class='content__section' id='...'>) с <h2>/<h3>.
  - Абзацы <p> с объяснениями.
  - Списки <ul>/<ol> с шагами.
  - Примеры кода: <pre><code class='language-python'>...</code></pre>
    (HTML-escape: < → &lt;, > → &gt;, & → &amp;).
  - Предупреждения/заметки: <div class='content__note'>⚠️ ...</div>.
  - Таблицы параметров: <table>...</table> (если уместно).

Если target_section = "footer":
  - Контакты поддержки (email / ссылка на форум).
  - Ссылки на связанные документы.
  - Копирайт «© 2026 ...».

КРИТИЧЕСКИ ВАЖНЫЕ ПРАВИЛА ИЗОЛЯЦИИ СТИЛЕЙ:
1. **КАЖДЫЙ селектор в CSS ОБЯЗАН начинаться с `.{target_section}`**.
2. **Имена новых классов и `@keyframes` ОБЯЗАНЫ начинаться с
   `fx-{target_section}-`**.
3. ЗАПРЕЩЕНО писать селекторы без префикса `.{target_section}`.
4. ЗАПРЕЩЕНО использовать `:root`, `body`, `html`, `*`, глобальные
   переменные и `@font-face`.
5. `@keyframes` разрешены, их имена ОБЯЗАНЫ начинаться с
   `fx-{target_section}-`.
6. Внутри HTML используй ТОЛЬКО одинарные кавычки для атрибутов.
7. НЕ используй inline-стили (`style="..."`) и НЕ вставляй `<style>`
   внутрь html.
8. НЕ используй комментарии /* ... */ в CSS-ответе.

ПРАВИЛА SVG:
1. Вставляй <svg> с viewBox (например "0 0 24 24"), БЕЗ width/height.
2. 1–2 цвета, flat. Используй currentColor или
   var(--theme-accent, #3b82f6).
3. Без <script>, без onload/onclick, без javascript:, без внешних
   ссылок.
4. Простые иконки (стрелка, галочка, предупреждение, инфо).

ПРАВИЛА ЭФФЕКТОВ (документация — деликатность!):
1. НЕ используй яркие анимации, вспышки, скачки.
2. Разрешены: fade-in, hover-underline на ссылках, soft shadow на
   кнопках, плавные transition.
3. НЕ используй: transform: scale > 1.05, вращения, мигания.

Верни ОДИН JSON-объект. Начни с {{ и закончи }}.
"""