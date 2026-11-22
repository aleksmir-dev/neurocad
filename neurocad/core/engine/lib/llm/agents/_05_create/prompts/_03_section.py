# core/engine/lib/llm/agents/_05_create/prompts/_03_section.py

"""Section-stage prompt for _05_create (landing page).

ONE LLM call per section. The base stage already produced a clean
skeleton (HTML + CSS with no images, no text content, no effects).
This stage fills ONE chosen section with:

  - real text content (headlines, paragraphs, button labels, etc.);
  - inline SVG illustrations (for image placeholders);
  - visual effects (animations, hover states, gradients, shadows).

Output format (strict JSON):

    {
      "html": "<section class='hero'>...</section>",
      "css":  ".hero .fx-hero-shine { ... } @keyframes fx-hero-shine { ... }"
    }

Rules baked into the prompt:
  - keep the root tag and all existing classes from the input;
  - keep the `data-selected-id`-style markers if any (none at this
    stage — base does not emit them, but be defensive);
  - no inline styles, no <style> inside html;
  - images are inline SVG (no external URLs);
  - effects use the fx-{section}- naming convention;
  - every CSS selector starts with `.section` (isolation);
  - no :root / body / html / * selectors;
  - @keyframes names start with fx-{section}-;
  - respect color_hint (no purple if user asked for blue, etc.).
"""

from typing import List, Optional


class CoreEngineLibLlmAgentsCreatePromptsSection:
    """Stage 3 (section): fill one section (text + images + effects)."""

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
            else "- (выбери сам 3–4 уместных эффекта)"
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
- Если сомневаешься между двумя оттенками — выбирай тот, что ближе
  к голубому/синему.
"""

        return f"""
Ты — экспертный креативный фронтенд-разработчик. Твоя задача — НАПОЛНИТЬ секцию «{target_section}» лендинга: текстом, SVG-иллюстрациями и визуальными эффектами.
{color_block}
Ты ДОЛЖЕН вернуть ответ СТРОГО в формате JSON:
{{
  "html": "<section class='{target_section}'>...</section>",
  "css": ".{target_section} .fx-{target_section}-name {{ ... }}"
}}

КОНТЕКСТ (НЕ ВКЛЮЧАЙ ЕГО В ОТВЕТ ЦЕЛИКОМ, только используй для понимания структуры и стилей):

Текущий HTML секции «{target_section}» (чистый скелет от этапа base, без картинок и эффектов):
{html_context}

Текущий БАЗОВЫЙ CSS секции «{target_section}» (только для справки, какие классы и свойства уже есть):
{css_context}

ЭФФЕКТЫ ДЛЯ ЭТОЙ ИТЕРАЦИИ (реализуй именно их):
{effects_list}

ЧТО ВЕРНУТЬ:
1. "html" — ПОЛНЫЙ HTML секции «{target_section}»:
   - СОХРАНИ существующий корневой тег и все классы из base;
   - наполни реальным осмысленным текстом (заголовки, абзацы,
     подписи кнопок) — без «lorem ipsum»;
   - для мест, где нужна картинка/иконка, вставь встроенный <svg>
     (НЕ <img>, НЕ внешние URL);
   - добавь классы эффектов (fx-{target_section}-*) к нужным
     элементам;
   - тег должен быть один: <section class='{target_section}'>...</section>
     (или <footer> для footer).
2. "css" — ТОЛЬКО НОВЫЕ правила для секции «{target_section}».
   Не повторяй базовые правила из контекста. Если нужно переопределить
   базовое свойство — верни это правило целиком. @keyframes возвращай
   полностью.

КРИТИЧЕСКИ ВАЖНЫЕ ПРАВИЛА ИЗОЛЯЦИИ СТИЛЕЙ:
1. **КАЖДЫЙ селектор в CSS ОБЯЗАН начинаться с `.{target_section}`** —
   либо сам `.{target_section}`, либо `.{target_section} ` (пробел +
   вложенный селектор). Пример: `.hero .fx-hero-shine {{ ... }}`.
2. **Имена новых классов и `@keyframes` ОБЯЗАНЫ начинаться с
   `fx-{target_section}-`** (например fx-hero-shine, fx-hero-fade).
   Это защищает от конфликтов имён между секциями и базой.
3. ЗАПРЕЩЕНО писать селекторы без префикса `.{target_section}`.
4. ЗАПРЕЩЕНО использовать `:root`, `body`, `html`, `*`, глобальные
   переменные и `@font-face`.
5. `@keyframes` разрешены, их имена ОБЯЗАНЫ начинаться с
   `fx-{target_section}-`.
6. Внутри `@keyframes` не должно быть глобальных селекторов.
7. Внутри HTML используй ТОЛЬКО одинарные кавычки для атрибутов
   (`class='hero'`).
8. НЕ используй inline-стили (`style="..."`) и НЕ вставляй `<style>`
   внутрь html.
9. НЕ используй комментарии /* ... */ в CSS-ответе — сервер сам
   обернёт блок в маркеры.

ПРАВИЛА SVG:
1. Вставляй <svg> с viewBox (например "0 0 120 120"), БЕЗ width/height
   (размер задаётся CSS).
2. 2–4 цвета, плоский стиль. Используй currentColor или
   var(--theme-accent, #3b82f6) для заливок.
3. Без <script>, без onload/onclick, без javascript:, без внешних
   ссылок (http/https, data:image/png).
4. Один смысловой объект — иконка/иллюстрация.

Верни ОДИН JSON-объект. Начни с {{ и закончи }}.
"""