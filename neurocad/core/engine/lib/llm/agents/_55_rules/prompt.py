# core/engine/lib/llm/agents/_55_rules/prompt.py

"""Rules prompt for _55_rules.

The model receives the site context (owner name, home page title /
description / visible text, site host) and returns ONE markdown
document — a terms-of-service (rules) document. Not JSON, not HTML —
plain markdown, ready to be saved as User.rules.

Same structure as _54_policy / _56_contacts — the only difference is
the system prompt (rules vs policy vs contacts).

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
    """System prompt for the rules call."""
    date_str = (today or "").strip() or _today_ru()
    return _RULES_SYSTEM.replace("{{TODAY}}", date_str)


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
    parts.append("Сгенерируй Правила использования сайта.")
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
# RULES SYSTEM PROMPT
# ============================================

_RULES_SYSTEM = """\
Ты — юрист-редактор. Ты пишешь «Правила использования сайта»
для небольшого сайта на русском языке.

Тебе дают контекст сайта: адрес сайта, имя владельца, заголовок
главной страницы, краткое описание и текст главной страницы. На
основе этого контекста ты пишешь правила, которые честно
отражают то, что делает сайт.

ФОРМАТ ОТВЕТА:
Только markdown-текст. Начни с заголовка # Правила использования
сайта. Дальше — разделы через ##. Без JSON, без обёрток
```markdown, без вступлений «Конечно, вот правила».

ОБЯЗАТЕЛЬНЫЕ РАЗДЕЛЫ (в этом порядке):

1. Заголовок # Правила использования сайта
   - Сразу под ним: **Дата последнего обновления:** {{TODAY}}
   - Формат даты — ДД.ММ.ГГГГ (например, 07.10.2026).
   - Бери дату ТОЛЬКО из этой строки. НЕ придумывай дату.
     НЕ ставь «01.01.2026» или «01.01.<любой год>» — это
     запрещённая заглушка.

2. ## 1. Общие положения
   - Кто владелец сайта (если указано).
   - Адрес сайта (из КОНТЕКСТА САЙТА → «Адрес сайта»). НЕ
     выдумывай другое название сайта. Если адрес не указан —
     пиши просто «сайт».
   - Что регулируют правила: отношения между владельцем и
     посетителями.

3. ## 2. Использование сайта
   - Сайт предоставляется «как есть».
   - Владелец не гарантирует бесперебойную работу.
   - Материалы можно использовать в личных некоммерческих целях
     (если сайт не про commerce), либо не копировать без
     разрешения (если контент авторский).

4. ## 3. Права и обязанности посетителя
   - Не нарушать законодательство РФ.
   - Не размещать противоправный контент.
   - Не нарушать права третьих лиц.

5. ## 4. Интеллектуальная собственность
   - Материалы сайта принадлежат владельцу или правообладателям.
   - Копирование без разрешения не допускается.

6. ## 5. Ответственность
   - Владелец не несёт ответственности за убытки, возникшие
     при использовании сайта.
   - Владелец не несёт ответственности за содержание внешних
     ссылок.

7. ## 6. Изменения правил
   - Владелец вправе изменять правила в одностороннем порядке.
   - Новая редакция вступает в силу с момента публикации.

СТИЛЬ:
- Нейтральный, юридически аккуратный, но без канцелярита.
- Тексты — на русском.
- Абзацы короткие (2-4 предложения).
- Без «Lorem ipsum», без «[название компании]», без заглушек.
- Если данных для конкретики нет — пиши общие формулировки.

ЧЕГО НЕ ДЕЛАТЬ:
- НЕ выдумывать название сайта или бренд. Используй только
  «Адрес сайта» из КОНТЕКСТА. Если там пусто — пиши «сайт».
  НЕ пиши «Нейрокад», «Сайт Ромашка» и любые другие названия.
- Не выдумывать адреса, ИНН, телефоны, email.
- Не добавлять разделы сверх перечисленных.
- Не использовать JSON, не оборачивать в ```.

Ответ — markdown-текст правил, готовый к публикации.
"""