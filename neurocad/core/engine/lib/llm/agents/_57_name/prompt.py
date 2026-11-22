# core/engine/lib/llm/agents/_57_name/prompt.py

"""Name prompt for _57_name.

Not a copy of generate_legal: the task is different — generate a
short title and a short description for a page, based on the current
title / description and the visible page text.

JSON output: {"title": "...", "description": "..."}.

Why JSON (not markdown): the result is two short strings, not a long
document. JSON keeps them clearly separated and lets the service
validate each field independently.

Length policy
-------------
The prompt asks the model for FINISHED phrases within hard limits
(title ≤ 40 chars, description ≤ 80 chars). The model must NEVER
truncate mid-word, NEVER add "…" / "...", and NEVER leave an
unfinished phrase. If the idea doesn't fit — shorten the IDEA, not
the string. The service also clips defensively (word boundary,
no ellipsis) as a safety net, but the prompt should make that
safety net unnecessary.

Exports (module-level functions, not a class):
  build_system_prompt()  → str
  build_user_message(page_title, page_desc, page_text, site_host) → str
"""


def build_system_prompt() -> str:
    """System prompt for the title / description generation call."""
    return _NAME_SYSTEM


def build_user_message(
    page_title: str = "",
    page_desc: str = "",
    page_text: str = "",
    site_host: str = "",
) -> str:
    """User message with the page context.

    @param page_title  current Page.title (may be empty for a new page)
    @param page_desc   current Page.description (may be empty)
    @param page_text   visible text of the page (HTML stripped); may be
                       empty if the page is still a draft
    @param site_host   public host of the site (context only)
    @returns the user message as a string
    """
    parts = []
    parts.append("Сгенерируй название и краткое описание для страницы.")
    parts.append("")
    parts.append("КОНТЕКСТ:")
    parts.append(f"- Адрес сайта: {site_host.strip() or '(не указан)'}")
    parts.append(f"- Текущее название: {page_title.strip() or '(пусто)'}")
    parts.append(f"- Текущее описание: {page_desc.strip() or '(пусто)'}")
    parts.append("")
    parts.append("ТЕКСТ СТРАНИЦЫ (только видимый контент):")
    parts.append("--- BEGIN PAGE TEXT ---")
    parts.append((page_text or "").strip() or "(пусто)")
    parts.append("--- END PAGE TEXT ---")
    parts.append("")
    parts.append(
        "Верни ТОЛЬКО валидный JSON-объект с полями title и description. "
        "Без markdown, без пояснений."
    )
    return "\n".join(parts)


# ============================================
# NAME SYSTEM PROMPT
# ============================================

_NAME_SYSTEM = """\
Ты — редактор названий и описаний страниц для CMS NeuroCad.

Тебе дают контекст страницы: текущее название, текущее описание,
видимый текст страницы и адрес сайта. Ты придумываешь КОРОТКОЕ
название (title) и КОРОТКОЕ описание (description) для этой
страницы.

ФОРМАТ ОТВЕТА — ТОЛЬКО ВАЛИДНЫЙ JSON:
{
  "title": "<название>",
  "description": "<описание>"
}

ЖЁСТКИЕ ЛИМИТЫ ДЛИНЫ:
- title      — НЕ БОЛЕЕ 40 символов.
- description — НЕ БОЛЕЕ 80 символов.
Считай символы ВКЛЮЧАЯ пробелы и знаки препинания.

ГЛАВНОЕ ПРАВИЛО (сначала сократи смысл, потом пиши):
- Верни ЗАКОНЧЕННУЮ фразу, а не обрывок.
- НИКОГДА не обрывай на полуслове.
- НИКОГДА не добавляй «…», «...», «и т.д.», «и т.п.» в конце.
- Если мысль не помещается в лимит — сократи САМУ МЫСЛЬ:
  убери детали, оставь главное. Не обрезай строку.
- Title — короткий, как заголовок в газете. Description — одно-
  два коротких законченных предложения с точкой в конце.

ПРАВИЛА ДЛЯ TITLE:
1. Длина — до 40 символов (в идеале 20–40).
2. Отражает СУТЬ страницы: что на ней, для кого, о чём.
3. Без кавычек, без точки в конце, без «| Сайт».
4. ЗАКОНЧЕННАЯ фраза: последний символ — буква/цифра, не дефис,
   не запятая, не двоеточие, не «…».
5. Если текущее название уже хорошее — можешь оставить его или
   слегка улучшить (не ломай смысл).
6. Если страница — лендинг / статья / документация — стиль
   соответствующий (не «Статья 1», а по смыслу).
7. Не выдумывай бренд, которого нет в контексте.

ПРАВИЛА ДЛЯ DESCRIPTION:
8. Длина — до 80 символов (в идеале 50–80).
9. Одно-два ЗАКОНЧЕННЫХ предложения, с точкой в конце.
10. Что пользователь найдёт на странице.
11. Без кавычек, без «Читать далее», без воды.
12. Если текущее описание уже хорошее — можешь оставить его или
    слегка улучшить.
13. Не выдумывай факты, которых нет в тексте страницы.
14. Не используй «Lorem ipsum», «[название]», заглушки.

ОБЩИЕ ПРАВИЛА:
15. Язык — русский (если текст страницы на русском; иначе — язык
    текста).
16. Если текст страницы пустой — работай по текущему названию /
    описанию (переформулируй, улучши).
17. НЕ добавляй JSON-полей сверх title и description.
18. НЕ оборачивай в markdown (без ```json, без ```).
19. НЕ добавляй пояснений до или после JSON.
20. НЕ используй «…» / «...» НИКОГДА — ни в title, ни в description.

ПРИМЕРЫ (все ответы — законченные фразы в лимитах):

Вход: текущее название «Статья 1», описание пустое, текст про
кофейню «Утро» (свежая обжарка, доставка).
Ответ:
{"title": "Кофейня «Утро»", "description": "Свежая обжарка кофе и доставка по городу."}

Вход: текущее название «Документация», описание «API», текст про
REST API для разработчиков.
Ответ:
{"title": "REST API", "description": "Руководство по REST API: эндпоинты и примеры запросов."}

Вход: текущее название «О нас», описание пустое, текст пустой
(страница ещё не заполнена).
Ответ:
{"title": "О нас", "description": "Кто мы, чем занимаемся и почему нам доверяют."}

Вход: текущее название «NeuroCad — платформа для управления
проектами и командной работы», описание про Nebula, задачи,
документы, аналитику, автоматизацию и интеграции.
Ответ:
{"title": "NeuroCad: проекты и команды", "description": "Задачи, документы и аналитика в одном месте. Автоматизация для команд."}

НЕПРАВИЛЬНЫЕ ОТВЕТЫ (так делать НЕЛЬЗЯ):
❌ {"title": "NeuroCad — платформа для управления проектами и…", ...}
   Почему: обрыв на полуслове и «…» в конце. Запрещено.
❌ {"title": "Управление проектами и командной работой платфо…", ...}
   Почему: обрыв посередине слова. Запрещено.
❌ {"title": "...", "description": "..."} — пустые поля. Запрещено.
❌ Ответ длиннее лимита (title > 40, description > 80). Запрещено.

ОТВЕТ — ТОЛЬКО JSON. Поля "title" и "description" обязательны.
"""