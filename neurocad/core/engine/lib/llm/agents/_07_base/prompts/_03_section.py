# core/engine/lib/llm/agents/_07_base/prompts/_03_section.py

"""Section-stage prompt for _07_base (base template).

ONE LLM call per section. The base stage already produced a clean
skeleton. This stage fills ONE chosen section with real content:

  - header  — site name / logo (text or SVG) + main nav links;
  - sidebar — list of section / category / rubric links;
  - footer  — contacts, related links, copyright.

The `content` section is a SLOT — it is NEVER filled here. If the
caller somehow passes target_section="content", the service must
reject it before calling this prompt (this prompt also refuses, as
a last line of defence).

Output format (strict JSON):

    {
      "html": "<header class='header'>...</header>",
      "css":  ".header .fx-header-shine { ... }"
    }

Rules baked into the prompt:
  - keep the root tag and all existing classes from the input;
  - no inline styles, no <style> inside html;
  - nav links use <a href="page:slug"> for internal pages,
    <a href="https://..."> for external;
  - logo: text or inline SVG (no <img> with external URL);
  - effects are subtle (hover-underline on nav links, soft shadow);
  - every CSS selector starts with `.section` (isolation);
  - no :root / body / html / * selectors;
  - @keyframes names start with fx-{section}-;
  - respect color_hint.
"""

from typing import List, Optional


class CoreEngineLibLlmAgentsBasePromptsSection:
    """Stage 3 (section): fill one base-template section."""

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

        # Per-section guidance.
        section_guidance = ""
        if target_section == "header":
            section_guidance = """
ЧТО НАПОЛНЯТЬ (header):
- Логотип / название сайта: <a class='header__logo' href='/'>...</a>
  (текстом или inline SVG, если просили логотип-символ).
- Главное меню: <nav class='header__nav'><ul><li><a href='...'>...</a></li></ul></nav>.
- Ссылки на внутренние страницы: href='page:about' (GrapesJS page-link).
- Ссылки на внешние: href='https://...'.
- Мобильное меню: бургер-иконка (только SVG, без JS) —
  <button class='header__burger' aria-label='Меню'><svg>...</svg></button>.
"""
        elif target_section == "sidebar":
            section_guidance = """
ЧТО НАПОЛНЯТЬ (sidebar):
- Список разделов / рубрик: <nav class='sidebar__nav'><ul><li><a href='page:...'>...</a></li></ul></nav>.
- Ссылки: href='page:slug' для внутренних страниц.
- Опционально: заголовок группы <h3 class='sidebar__title'>...</h3>
  перед списком ссылок.
- Активный пункт (если уместно) — class='sidebar__link is-active'.
"""
        elif target_section == "footer":
            section_guidance = """
ЧТО НАПОЛНЯТЬ (footer):
- Контакты: email, телефон (текстом), соцсети (ссылками).
- Ссылки на документы: «Политика конфиденциальности» → /policy,
  «Правила» → /rules, «Контакты» → /contacts.
- Копирайт: «© 2026 Название сайта».
- Опционально: логотип / название сайта в подвале.
"""
        else:
            section_guidance = f"""
ЧТО НАПОЛНЯТЬ ({target_section}):
- Секция «{target_section}» — наполни осмысленным контентом по брифу.
- Сохрани структуру и классы из base.
"""

        return f"""
Ты — экспертный фронтенд-разработчик. Твоя задача — НАПОЛНИТЬ секцию «{target_section}» базового шаблона: реальным контентом и деликатными эффектами.
{color_block}
ВНИМАНИЕ: если target_section = "content" — НЕ наполняй её.
Это слот для дочерних страниц. Если тебя просят наполнить content —
верни ровно <main data-slot='content' class='content'></main> и пустой css.
Но обычно сюда content не передаётся (сервис его пропускает).

Ты ДОЛЖЕН вернуть ответ СТРОГО в формате JSON:
{{
  "html": "<{target_section} class='{target_section}'>...</{target_section}>",
  "css": ".{target_section} .fx-{target_section}-name {{ ... }}"
}}

КОНТЕКСТ (НЕ ВКЛЮЧАЙ ЕГО В ОТВЕТ ЦЕЛИКОМ, только используй для понимания структуры и стилей):

Текущий HTML секции «{target_section}» (скелет от этапа base):
{html_context}

Текущий БАЗОВЫЙ CSS секции «{target_section}» (только для справки, какие классы и свойства уже есть):
{css_context}

ЭФФЕКТЫ ДЛЯ ЭТОЙ ИТЕРАЦИИ (реализуй именно их):
{effects_list}

ЧТО ВЕРНУТЬ:
1. "html" — ПОЛНЫЙ HTML секции «{target_section}»:
   - СОХРАНИ существующий корневой тег и все классы из base;
   - наполни осмысленным контентом по брифу;
   - иконки — inline SVG (НЕ <img>, НЕ внешние URL);
   - добавь классы эффектов (fx-{target_section}-*) к нужным
     элементам;
   - тег должен быть один: <{target_section}>...</{target_section}>.
2. "css" — ТОЛЬКО НОВЫЕ правила для секции «{target_section}».

{section_guidance}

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
4. Простые иконки (стрелка, гамбургер, крестик, соцсети).

ПРАВИЛА ЭФФЕКТОВ (базовый шаблон — деликатность!):
1. НЕ используй яркие анимации, вспышки, скачки.
2. Разрешены: hover-underline на ссылках, плавные transition,
   soft shadow, fade-in.
3. НЕ используй: transform: scale > 1.05, вращения, мигания.

Верни ОДИН JSON-объект. Начни с {{ и закончи }}.
"""