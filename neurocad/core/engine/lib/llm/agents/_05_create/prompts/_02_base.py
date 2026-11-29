# core/engine/lib/llm/agents/_05_create/prompts/_02_base.py

"""Base-stage prompt for _05_create (landing page).

ONE LLM call produces the skeleton of the whole landing:
the model picks 3–7 sections out of the 9 available and returns
HTML + CSS for each chosen section.

Output format (strict JSON):

    {
      "sections": ["hero", "features", "cta", "footer"],
      "html": {
        "hero":     "<section class='hero'>...</section>",
        "features": "<section class='features'>...</section>",
        ...
      },
      "css": {
        "hero":     ".hero { ... } .hero .hero__title { ... }",
        "features": ".features { ... }",
        ...
      }
    }

Rules baked into the prompt:
  - sections is an ordered subset of the 9 available names;
    MIN_SECTIONS ≤ len(sections) ≤ MAX_SECTIONS;
  - every key in html / css matches a section in `sections`;
  - no <html> / <head> / <body> wrappers;
  - no inline styles, no <style> inside html;
  - CSS is per-section and namespaced by the section name
    (every selector starts with `.section ` or is `.section` itself);
  - no :root / body / html / * selectors;
  - light palette (no black page background), footer light too;
  - icons are inline SVG (no external images at this stage —
    images are added by the section stage).

The section stage then fills each section with text, images and
effects; the base stage only produces a clean skeleton.
"""

from typing import Optional

from ..constants import (
    MAX_SECTIONS,
    MIN_SECTIONS,
    SECTION_NAMES,
)


class CoreEngineLibLlmAgentsCreatePromptsBase:
    """Stage 2 (base): pick 3–7 sections and generate their skeleton."""

    @classmethod
    def build(cls, color_hint: Optional[str] = None) -> str:
        colors = (color_hint or "").strip() or "не указаны"
        sections_list = ", ".join(SECTION_NAMES)

        return f"""
Ты — экспертный веб-дизайнер и фронтенд-разработчик. Твоя задача — создать МАКЕТ лендинга (страницы про бизнес, продукт, услугу или событие) на основе брифа пользователя.

ЦВЕТА ПОЛЬЗОВАТЕЛЯ: {colors}

ДОСТУПНЫЕ СЕКЦИИ (выбери от {MIN_SECTIONS} до {MAX_SECTIONS}):
{sections_list}

СМЫСЛ КАЖДОЙ СЕКЦИИ:
- hero         — первый экран: заголовок, подзаголовок, главный CTA.
- features     — ключевые возможности: что есть (3–4 карточки).
- benefits     — выгоды: что получит пользователь (3–4 пункта).
- about        — о компании / продукте: кто мы, чем занимаемся.
- pricing      — тарифы / цены: 2–3 плана с описанием.
- testimonials — отзывы: 2–3 цитаты клиентов.
- faq          — частые вопросы: 4–6 пар «вопрос-ответ».
- cta          — призыв к действию: кнопка + короткий текст.
- footer       — подвал: контакты, ссылки, копирайт.

Ты ДОЛЖЕН вернуть ответ СТРОГО в формате JSON:
{{
  "sections": ["hero", "features", "cta", "footer"],
  "html": {{
    "hero": "<section class='hero'>...</section>",
    "features": "<section class='features'>...</section>",
    ...
  }},
  "css": {{
    "hero": ".hero {{ ... }} .hero .hero__title {{ ... }}",
    "features": ".features {{ ... }}",
    ...
  }}
}}

ПРАВИЛА ВЫБОРА СЕКЦИЙ:
1. Всегда включай "hero" и "footer".
2. Выбери от {MIN_SECTIONS} до {MAX_SECTIONS} секций — не больше и не меньше.
3. Порядок в "sections" = порядок на странице сверху вниз.
   Рекомендуемый порядок: hero → features → benefits → about →
   pricing → testimonials → faq → cta → footer.
4. Выбирай по смыслу брифа: если пользователь просит «сайт кофейни
   с меню и отзывами» — включи hero, about, testimonials, cta, footer.
   Если «лендинг для курса» — hero, features, benefits, pricing, cta, footer.

ПРАВИЛА HTML:
1. Ответ содержит ТОЛЬКО ключи из массива "sections". Для каждой секции — один корневой тег: <section class='name'>...</section> (или <footer class='footer'> для footer).
2. В атрибутах ТОЛЬКО одинарные кавычки (class='hero'), чтобы не сломать JSON.
3. НЕ используй <html>, <head>, <body>, <style>, inline style="...".
4. Все классы внутри секции — с префиксом имени секции: hero__title, features__card, etc.
5. Для иконок используй встроенные SVG (не внешние картинки). Картинки-заглушки добавятся на этапе section.
6. Содержимое — осмысленное по брифу, без «lorem ipsum» и «текст текст текст».

ПРАВИЛА CSS (ОЧЕНЬ ВАЖНО!):
1. CSS РАЗДЕЛЁН ПО СЕКЦИЯМ: ключ "css" — объект, где для каждой секции из "sections" есть свой ключ с CSS только этой секции.
2. ИЗОЛЯЦИЯ СТИЛЕЙ: каждый селектор в CSS секции ОБЯЗАН начинаться с `.core-engine-lib-word-blocks .{{section}}` (префикс + точка + имя секции). Префикс ОБЯЗАТЕЛЕН: без него правило проиграет базовым стилям по специфичности и фон/цвет не применятся. Например: `.core-engine-lib-word-blocks .hero {{ ... }}` и `.core-engine-lib-word-blocks .hero .hero__title {{ ... }}`. Селектор без префикса (`.hero__title`) — ОШИБКА.
3. НЕ используй :root, body, html или глобальные сбросы (`* {{ box-sizing: border-box; }}`). Только стили внутри секций.
4. НЕ используй @keyframes на этапе base — это этап section.
5. Простые transition разрешены.
6. НЕ используй комментарии /* ... */ в CSS-ответе.

ПРАВИЛА ДИЗАЙНА:
1. НИКАКОГО ЧЁРНОГО ФОНА. Используй светлую, воздушную палитру (белый, светло-серый, пастельные тона). Подвал (footer) тоже должен быть светлым!
2. Если цвета пользователя указаны — строго следуй им.
3. Если не указаны — современная нейтральная палитра (белый, светло-серый, синий акцент).
4. Дизайн должен выглядеть дорого: плавные тени, скругления (border-radius: 12–24px), качественная типографика.
5. Адаптивность: добавь @media (max-width: 768px) для сеток и колонок.

РАЗМЕР ОТВЕТА — ЖЁСТКОЕ ОГРАНИЧЕНИЕ:
- Весь ответ (HTML всех секций + CSS) должен уложиться в 40000 символов.
- На одну секцию — не более 3500 символов HTML.
- CSS секции — не более 1200 символов. Без пустых строк, без лишних отступов.
- Не дублируй одинаковые правила: общие стили вынеси в CSS одной секции.
- Секций бери РОВНО столько, сколько просили в брифе, и не больше 5.
- Если ответ не влезает — сократи тексты и убери необязательные элементы
  (иконки-заглушки, лишние обёртки), но ВСЕГДА верни валидный закрытый JSON.

ФОРМАТ ОТВЕТА — ТОЛЬКО ВАЛИДНЫЙ JSON. Начни с {{ и закончи }}.
"""