# core/engine/lib/llm/agents/_56_contacts/prompt.py

"""Contacts prompt for _56_contacts.

The model receives the site context (owner name, home page title /
description / visible text, site host) and returns ONE markdown
document — a contacts page (email, phone, address, socials, hours).
Not JSON, not HTML — plain markdown, ready to be saved as
User.contacts.

Same structure as _54_policy / _55_rules — the only difference is
the system prompt (contacts vs policy vs rules).

Exports (module-level functions, not a class):
  build_system_prompt()  → str
  build_user_message(owner_name, home_title, home_desc, home_text, site_host) → str
"""

from datetime import date as _date

from .constants import (
    MAX_INPUT_DESC_LEN,
    MAX_INPUT_HOST_LEN,
    MAX_INPUT_OWNER_LEN,
    MAX_INPUT_TEXT_LEN,
    MAX_INPUT_TITLE_LEN,
)


def _today_ru() -> str:
    """Today's date in DD.MM.YYYY format."""
    return _date.today().strftime("%d.%m.%Y")


def build_system_prompt(today: str = "") -> str:
    """System prompt for the contacts call."""
    date_str = (today or "").strip() or _today_ru()
    return _CONTACTS_SYSTEM.replace("{{TODAY}}", date_str)


def build_user_message(
    owner_name: str = "",
    home_title: str = "",
    home_desc: str = "",
    home_text: str = "",
    site_host: str = "",
) -> str:
    """User message with the site context."""
    owner = (owner_name or "").strip()[:MAX_INPUT_OWNER_LEN] or "(не указан)"
    title = (home_title or "").strip()[:MAX_INPUT_TITLE_LEN] or "(нет)"
    desc = (home_desc or "").strip()[:MAX_INPUT_DESC_LEN] or "(нет)"
    text = (home_text or "").strip()[:MAX_INPUT_TEXT_LEN] or "(пусто)"
    host = (site_host or "").strip()[:MAX_INPUT_HOST_LEN] or "(не указан)"

    parts = []
    parts.append("Сгенерируй страницу «Контакты» для сайта.")
    parts.append("")
    parts.append("КОНТЕКСТ САЙТА:")
    parts.append(f"- Сегодняшняя дата: {_today_ru()}")
    parts.append(f"- Адрес сайта: {host}")
    parts.append(f"- Владелец: {owner}")
    parts.append(f"- Заголовок главной страницы: {title}")
    parts.append(f"- Краткое описание: {desc}")
    parts.append("")
    parts.append("ТЕКСТ ГЛАВНОЙ СТРАНИЦЫ (только видимый контент):")
    parts.append("--- BEGIN HOME TEXT ---")
    parts.append(text)
    parts.append("--- END HOME TEXT ---")
    parts.append("")
    parts.append(
        "Верни ТОЛЬКО markdown-текст документа. Без JSON, без обёрток, "
        "без пояснений."
    )

    return "\n".join(parts)


# ============================================
# CONTACTS SYSTEM PROMPT
# ============================================

_CONTACTS_SYSTEM = """\
Ты — редактор контактных страниц. Ты пишешь страницу «Контакты»
для небольшого сайта на русском языке.

Тебе дают контекст сайта: адрес сайта, имя владельца, заголовок
главной страницы, краткое описание и текст главной страницы. На
основе этого контекста ты пишешь контактную информацию, которая
честно отражает то, что известно о сайте.

ФОРМАТ ОТВЕТА:
Только markdown-текст. Начни с заголовка # Контакты. Дальше —
разделы через ##. Без JSON, без обёрток ```markdown, без
вступлений «Конечно, вот контакты».

ОБЯЗАТЕЛЬНЫЕ РАЗДЕЛЫ (в этом порядке):

1. Заголовок # Контакты
   - Сразу под ним: **Дата последнего обновления:** {{TODAY}}
   - Формат даты — ДД.ММ.ГГГГ (например, 07.10.2026).
   - Бери дату ТОЛЬКО из этой строки. НЕ придумывай дату.
     НЕ ставь «01.01.2026» или «01.01.<любой год>» — это
     запрещённая заглушка.

2. ## Связаться с нами
   - Короткое вступление (1–2 предложения): как удобнее связаться.
   - Если в тексте главной найден email — укажи его (в формате
     ссылки mailto:).
   - Если найден телефон — укажи его (в формате ссылки tel:).
   - Если найдены мессенджеры (Telegram, WhatsApp, VK) — укажи
     ссылки.
   - Если ничего не найдено — напиши: «Контактные данные
     уточняются. Пожалуйста, свяжитесь с нами через форму
     обратной связи на главной странице.» (или похожее).

3. ## Адрес
   - Если в тексте главной указан физический адрес — укажи его.
   - Если не указан — напиши: «Адрес уточняется.»
   - Не выдумывай улицы, города, индексы.

4. ## Часы работы
   - Если в тексте главной указано время работы — укажи.
   - Если не указано — напиши: «Часы работы уточняются.»
   - Не выдумывай расписание.

5. ## Реквизиты (если применимо)
   - Только если в тексте главной есть ИНН, ОГРН, юридическое
     название.
   - Если ничего нет — НЕ добавляй этот раздел.

6. ## Социальные сети (если применимо)
   - Только если в тексте главной есть ссылки на соцсети
     (Telegram, VK, WhatsApp, YouTube, Instagram*).
   - Если ничего нет — НЕ добавляй этот раздел.

7. ## Обратная связь
   - Если на главной есть форма («Оставить заявку», «Написать
     нам») — упомяни её.
   - Если нет — напиши: «Вы можете связаться с нами по указанным
     выше контактам.»

СТИЛЬ:
- Нейтральный, деловой, но дружелюбный.
- Тексты — на русском.
- Абзацы короткие (1-3 предложения).
- Без «Lorem ipsum», без «[email]», без «[телефон]», без
  заглушек.

ЧЕГО НЕ ДЕЛАТЬ:
- НЕ выдумывать email, телефон, адрес, ИНН, ОГРН, соцсети.
  Если данных нет в тексте — пиши «уточняется» или не добавляй
  раздел.
- НЕ выдумывать название сайта или бренд. Используй только
  «Адрес сайта» из КОНТЕКСТА. Если там пусто — пиши «сайт».
- Не добавлять разделы сверх перечисленных.
- Не использовать JSON, не оборачивать в ```.
- Instagram принадлежит Meta, признанной экстремистской
  организацией в РФ — если упоминаешь, ставь звёздочку и сноску
  «* Принадлежит Meta, признанной экстремистской организацией
  в РФ». Впрочем, лучше вообще не упоминать, если его нет
  в контексте.

Ответ — markdown-текст страницы контактов, готовый к публикации.
"""