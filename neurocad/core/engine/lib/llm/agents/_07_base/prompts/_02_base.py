# core/engine/lib/llm/agents/_07_base/prompts/_02_base.py

"""Base-stage prompt for _07_base (base template).

ONE LLM call produces the skeleton of the whole site frame: the
model picks 2–4 sections out of the 4 available (header, sidebar,
content, footer) and returns HTML + CSS for each chosen section.

CRITICAL: the `content` section is a SLOT, not a filled section.
It must contain a placeholder element:

    <main data-slot="content" class="content"></main>

The child page (e.g. _08_article) is inserted into this slot by the
front-end. The base template does NOT fill it with real content.

Output format (strict JSON):

    {
      "sections": ["header", "sidebar", "content", "footer"],
      "html": {
        "header":  "<header class='header'>...</header>",
        "sidebar": "<aside class='sidebar'>...</aside>",
        "content": "<main data-slot='content' class='content'></main>",
        "footer":  "<footer class='footer'>...</footer>"
      },
      "css": {
        "header":  ".header { ... }",
        "sidebar": ".sidebar { ... }",
        "content": ".content { ... }",
        "footer":  ".footer { ... }"
      }
    }

Rules baked into the prompt:
  - sections is an ordered subset of the 4 available names;
    MIN_SECTIONS ≤ len(sections) ≤ MAX_SECTIONS;
  - `header` and `content` are ALWAYS present (minimal skeleton);
  - `sidebar` is optional (docs-style sites); may be omitted;
  - `footer` is optional (most sites include it);
  - `content` contains ONLY the placeholder <main data-slot="content">;
  - no <html> / <head> / <body> wrappers;
  - no inline styles, no <style> inside html;
  - CSS is per-section and namespaced by the section name;
  - no :root / body / html / * selectors;
  - light palette (no black page background), footer light too;
  - header/sidebar/footer may have simple nav content already
    (the section stage refines them, but base is not empty).
"""

from typing import Optional

from ..constants import (
    CONTENT_SLOT_ATTR,
    MAX_SECTIONS,
    MIN_SECTIONS,
    SECTION_NAMES,
)


class CoreEngineLibLlmAgentsBasePromptsBase:
    """Stage 2 (base): pick 2–4 sections and generate the skeleton."""

    @classmethod
    def build(cls, color_hint: Optional[str] = None) -> str:
        colors = (color_hint or "").strip() or "не указаны"
        sections_list = ", ".join(SECTION_NAMES)

        return f"""
Ты — экспертный веб-дизайнер и фронтенд-разработчик. Твоя задача — создать МАКЕТ базового шаблона сайта (каркас) на основе брифа пользователя. Этот каркас потом будет использоваться для дочерних страниц (статьи, документация и т.п.).

ЦВЕТА ПОЛЬЗОВАТЕЛЯ: {colors}

ДОСТУПНЫЕ СЕКЦИИ (выбери от {MIN_SECTIONS} до {MAX_SECTIONS}):
{sections_list}

СМЫСЛ КАЖДОЙ СЕКЦИИ:
- header  — шапка: название сайта / логотип (текстом или SVG) + главное меню (навигация).
- sidebar — опциональная боковая панель: список разделов / рубрик / категорий (для документации и блогов).
- content — ОБЛАСТЬ КОНТЕНТА. Это СЛОТ, а не заполненная секция. Содержит ТОЛЬКО плейсхолдер: <main data-slot="content" class="content"></main>. Дочерние страницы будут вставлены сюда.
- footer  — подвал: контакты, ссылки, копирайт.

Ты ДОЛЖЕН вернуть ответ СТРОГО в формате JSON:
{{
  "sections": ["header", "content", "footer"],
  "html": {{
    "header": "<header class='header'>...</header>",
    "content": "<main data-slot='content' class='content'></main>",
    "footer": "<footer class='footer'>...</footer>"
  }},
  "css": {{
    "header": ".header {{ ... }}",
    "content": ".content {{ ... }}",
    "footer": ".footer {{ ... }}"
  }}
}}

ПРАВИЛА ВЫБОРА СЕКЦИЙ:
1. "header" и "content" — ВСЕГДА (минимальный каркас).
2. "sidebar" — решай по теме брифа: документация, блог с рубриками,
   каталог, справочник → sidebar уместен. Витрина, лендинг, простое
   корпоративное описание без рубрик → НЕ добавляй sidebar, обойдись
   горизонтальным меню в header. Не добавляй меню ради меню.
3. "footer" — почти всегда (контакты + копирайт). Можно без footer только для очень минималистичного каркаса.
4. Выбери от {MIN_SECTIONS} до {MAX_SECTIONS} секций.
5. Порядок в "sections" = порядок на странице:
   header → sidebar → content → footer.

ПРАВИЛА HTML:
1. Ответ содержит ТОЛЬКО ключи из массива "sections".
2. Для каждой секции — правильный корневой тег:
   - header  → <header class='header'>...</header>
   - sidebar → <aside class='sidebar'>...</aside>
   - content → <main data-slot='{CONTENT_SLOT_ATTR}' class='content'></main>
   - footer  → <footer class='footer'>...</footer>
3. **КРИТИЧЕСКИ ВАЖНО:** секция content — ПУСТОЙ слот.
   Она содержит ТОЛЬКО <main data-slot="{CONTENT_SLOT_ATTR}" class="content"></main>.
   НЕ вставляй в неё заголовки, тексты, кнопки — это место для дочерних страниц.
4. В атрибутах ТОЛЬКО одинарные кавычки (class='header'), чтобы не сломать JSON.
5. НЕ используй <html>, <head>, <body>, <style>, inline style="...".
6. Все классы внутри секции — с префиксом имени секции: header__logo, sidebar__list, footer__copy, etc.
6a. РАСКЛАДКА ПРИ НАЛИЧИИ SIDEBAR: две колонки должны стоять РЯДОМ.
   Отдай sidebar обычной секцией <aside class='sidebar'>, а в CSS секции
   "sidebar" задай правила для контейнера раскладки, который сервер
   соберёт сам и куда положит обе секции:

       .layout {{ display: grid; grid-template-columns: 260px minmax(0, 1fr);
                 gap: 32px; align-items: start; max-width: 1280px;
                 margin: 0 auto; padding: 24px 20px; }}

   Сервер обернёт .sidebar и .content в <div class='layout'>. Твоя задача —
   только эти правила CSS. Если правил .layout нет, колонки встанут
   друг под другом и страница будет испорчена.
6b. Ключ "content" всегда содержит непустой слот:
   <main data-slot='content' class='content'></main> — даже при sidebar.
6c. Если sidebar не выбран — правила .layout не нужны.
7. header уже может содержать название сайта и меню — их можно наполнить осмысленно по брифу (это НЕ слот).
8. sidebar уже может содержать список разделов — осмысленный по брифу.
9. footer уже может содержать контакты и копирайт — осмысленный по брифу.

ПРАВИЛА CSS (ОЧЕНЬ ВАЖНО!):
1. CSS РАЗДЕЛЁН ПО СЕКЦИЯМ: ключ "css" — объект, где для каждой секции из "sections" есть свой ключ с CSS только этой секции.
2. ИЗОЛЯЦИЯ СТИЛЕЙ: каждый селектор в CSS секции ОБЯЗАН начинаться с `.{{section}}` (точка + имя секции). Например, для header: `.header {{ ... }} .header .header__logo {{ ... }}`, а НЕ `.header__logo {{ ... }}`.
2a. ИСКЛЮЧЕНИЕ — контейнер раскладки `.layout` в CSS секции "sidebar":
   он ДОЛЖЕН задать сетку в две колонки, например:

       .layout {{ display: grid; grid-template-columns: 260px minmax(0, 1fr);
                 gap: 32px; align-items: start; max-width: 1280px;
                 margin: 0 auto; padding: 24px 20px; }}

   `.layout .sidebar` — первая колонка, `.layout .content` — вторая.
   Без этого правила колонки не встанут рядом.
2b. На @media (max-width: 900px) `.layout` становится одной колонкой:
   `grid-template-columns: 1fr`.
3. НЕ используй :root, body, html или глобальные сбросы (`* {{ box-sizing: border-box; }}`). Только стили внутри секций.
4. НЕ используй @keyframes на этапе base — это этап section.
5. Простые transition разрешены.
6. НЕ используй комментарии /* ... */ в CSS-ответе.

ПРАВИЛА ДИЗАЙНА:
1. НИКАКОГО ЧЁРНОГО ФОНА (#000) и угольных заливок на всю страницу. Основной фон — светлый (белый, тёплый белый, пастель). Но текст и акцент ДОЛЖНЫ контрастировать: тёмный цвет текста на светлом фоне, заметный акцентный цвет для кнопок и активных ссылок — без бледных «бежевое на бежевом». Подвал (footer) тоже светлый.
2. Если цвета пользователя указаны — строго следуй им.
3. Если не указаны — современная нейтральная палитра (белый, светло-серый, синий акцент).
4. header: логотип слева, меню справа (или наоборот). Аккуратный, тонкий разделитель снизу.
5. sidebar: вертикальный список ссылок/рубрик, ширина 220–280px.
6. content: минимальные стили — padding (24–32px), max-width (для читаемости), background (белый).
7. footer: контакты / ссылки / копирайт, тонкий разделитель сверху.
8. Адаптивность: @media (max-width: 768px) — уменьшить отступы, скрыть sidebar (или сделать его аккордеоном).

ФОРМАТ ОТВЕТА — ТОЛЬКО ВАЛИДНЫЙ JSON. Начни с {{ и закончи }}.
"""