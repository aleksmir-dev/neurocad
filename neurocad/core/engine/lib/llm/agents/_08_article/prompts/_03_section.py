# core/engine/lib/llm/agents/_08_article/prompts/_03_section.py

"""Section-stage prompt for _08_article (article / longread).

ONE LLM call fills the article with real text. There is exactly one
section — `article` — so this is a single call, not a loop.

Output format (strict JSON):

    {
      "html": "<article class='article'><h1>...</h1>...</article>",
      "css":  ".article .fx-article-shine { ... }"
    }

Rules baked into the prompt:
  - keep the root tag and all existing classes from the input;
  - write the FULL longread text (not placeholders) according to
    the brief: topic, style, length, elements, details;
  - preserve the structure from base (h1 / lead / sections /
    paragraphs / lists / quotes / figures);
  - text style follows the brief (neutral / conversational /
    scientific / artistic / business);
  - images: keep inline SVG from base, or replace with a more
    relevant inline SVG — no <img>, no external URLs;
  - effects are subtle (fade-in for sections, hover-underline on
    links) — readability first;
  - every CSS selector starts with `.article` (isolation);
  - no :root / body / html / * selectors;
  - @keyframes names start with fx-article-;
  - respect color_hint.
"""

from typing import List, Optional


class CoreEngineLibLlmAgentsArticlePromptsSection:
    """Stage 3 (section): fill the article with real longread text."""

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
Ты — экспертный редактор и копирайтер. Твоя задача — НАПОЛНИТЬ статью (лонгрид) реальным текстом по брифу пользователя.
{color_block}
Ты ДОЛЖЕН вернуть ответ СТРОГО в формате JSON:
{{
  "html": "<article class='article'>...</article>",
  "css": ".article .fx-article-name {{ ... }}"
}}

КОНТЕКСТ (НЕ ВКЛЮЧАЙ ЕГО В ОТВЕТ ЦЕЛИКОМ, только используй для понимания структуры и стилей):

Текущий HTML статьи (скелет от этапа base, со структурой, но без полного текста):
{html_context}

Текущий БАЗОВЫЙ CSS статьи (только для справки, какие классы и свойства уже есть):
{css_context}

ЭФФЕКТЫ ДЛЯ ЭТОЙ ИТЕРАЦИИ (реализуй именно их):
{effects_list}

ЧТО ВЕРНУТЬ:
1. "html" — ПОЛНЫЙ HTML статьи:
   - СОХРАНИ существующий корневой тег <article class='article'> и все классы из base;
   - ЗАПОЛНИ реальным текстом по брифу:
     * <h1> — заголовок (осмысленный, по теме);
     * <p class='article__lead'> — вводный абзац;
     * <h2>/<h3> — подзаголовки разделов;
     * <p> — полные абзацы (3–5 предложений каждый);
     * <ul>/<ol> — списки (если в брифе);
     * <blockquote class='article__quote'> — цитата (если в брифе);
     * <figure class='article__figure'><svg>...</svg><figcaption>...</figcaption></figure> — иллюстрация (inline SVG).
   - СОХРАНИ структуру из base (то же количество разделов, если не просили иначе);
   - добавь классы эффектов (fx-article-*) к нужным элементам;
   - тег должен быть один: <article class='article'>...</article>.
2. "css" — ТОЛЬКО НОВЫЕ правила для статьи.

ГЛАВНОЕ ПРАВИЛО — ТЕКСТ:
1. Пиши ЖИВОЙ, осмысленный текст по теме брифа.
2. НЕ используй «lorem ipsum», «текст текст текст», «[название]», «[вставьте здесь]».
3. Стиль текста — строго по брифу:
   - «нейтральный» — информативный, без эмоций;
   - «разговорный» — от первого лица, живо, с примерами;
   - «научный» — точный, с фактами и терминами;
   - «художественный» — образный, с метафорами;
   - «деловой» — чёткий, структурированный.
4. Длина — по брифу:
   - «короткая» — 5–10 абзацев;
   - «средняя» — 10–20 абзацев;
   - «длинная» — 20+ абзацев.
5. Каждый абзац — 2–5 предложений. Не дроби на однострочные.
6. Вводный абзац (<p class='article__lead'>) — 1–2 предложения, цепляет.
7. Главная мысль из брифа должна проходить через всю статью.

КРИТИЧЕСКИ ВАЖНЫЕ ПРАВИЛА ИЗОЛЯЦИИ СТИЛЕЙ:
1. **КАЖДЫЙ селектор в CSS ОБЯЗАН начинаться с `.article`** (точка + article).
2. **Имена новых классов и `@keyframes` ОБЯЗАНЫ начинаться с
   `fx-article-`**.
3. ЗАПРЕЩЕНО писать селекторы без префикса `.article`.
4. ЗАПРЕЩЕНО использовать `:root`, `body`, `html`, `*`, глобальные
   переменные и `@font-face`.
5. `@keyframes` разрешены, их имена ОБЯЗАНЫ начинаться с
   `fx-article-`.
6. Внутри HTML используй ТОЛЬКО одинарные кавычки для атрибутов.
7. НЕ используй inline-стили (`style="..."`) и НЕ вставляй `<style>`
   внутрь html.
8. НЕ используй комментарии /* ... */ в CSS-ответе.

ПРАВИЛА SVG:
1. Вставляй <svg> с viewBox (например "0 0 800 450"), БЕЗ width/height.
2. 2–4 цвета, flat. Используй currentColor или
   var(--theme-accent, #3b82f6).
3. Без <script>, без onload/onclick, без javascript:, без внешних
   ссылок.
4. Иллюстрация должна быть по теме абзаца — не абстрактная.

ПРАВИЛА ЭФФЕКТОВ (лонгрид — деликатность!):
1. НЕ используй яркие анимации, вспышки, скачки.
2. Разрешены: fade-in для разделов, hover-underline на ссылках,
   плавные transition, мягкие тени.
3. НЕ используй: transform: scale > 1.05, вращения, мигания.

Верни ОДИН JSON-объект. Начни с {{ и закончи }}.
"""