# core/engine/lib/llm/agents/_54_policy/prompt.py

"""Policy prompt for _54_policy.

The model receives the site context (owner name, home page title /
description / visible text, site host) and returns ONE markdown
document — a privacy policy. Not JSON, not HTML — plain markdown,
ready to be saved as User.policy.

Why not JSON: legal texts are long (3–6 KB). Wrapping them into a
JSON string forces the model to escape quotes and newlines, and a
single unescaped character corrupts the whole response. Plain
markdown is more robust — the only wrapper we strip is an optional
``` fence.

Why the date is passed explicitly: left to itself, the model picks
a "typical" date and almost always writes 01.01.<year>. So the date
is computed on the server (today, in the server's timezone) and
injected into both the user message and the system prompt.

Why the host is passed explicitly: left to itself, the model
invents a brand ("Нейрокад", "Кофейня Ромашка", etc.). So the
actual public host is injected and the model is told to use it.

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
    """System prompt for the policy call.

    @param today  today's date in DD.MM.YYYY. Embedded into the prompt
                  so the model does not invent it. If empty, defaults
                  to _today_ru().
    @returns the full system prompt as a string
    """
    date_str = (today or "").strip() or _today_ru()
    return _POLICY_SYSTEM.replace("{{TODAY}}", date_str)


def build_user_message(
    owner_name: str = "",
    home_title: str = "",
    home_desc: str = "",
    home_text: str = "",
    site_host: str = "",
) -> str:
    """User message with the site context.

    @param owner_name  site owner's display name (User.name) or ""
    @param home_title  home page title, or ""
    @param home_desc   home page description, or ""
    @param home_text   visible text of the home page (stripped of HTML,
                       trimmed), or ""
    @param site_host   site's public host, e.g. "neurocad.ru" or
                       "user1.neurocad.ru". Or "".
    @returns the user message as a string
    """
    owner = (owner_name or "").strip()[:MAX_INPUT_OWNER_LEN] or "(не указан)"
    title = (home_title or "").strip()[:MAX_INPUT_TITLE_LEN] or "(нет)"
    desc = (home_desc or "").strip()[:MAX_INPUT_DESC_LEN] or "(нет)"
    text = (home_text or "").strip()[:MAX_INPUT_TEXT_LEN] or "(пусто)"
    host = (site_host or "").strip()[:MAX_INPUT_HOST_LEN] or "(не указан)"

    parts = []
    parts.append("Сгенерируй Политику обработки персональных данных для сайта.")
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
# POLICY SYSTEM PROMPT
# ============================================

_POLICY_SYSTEM = """\
Ты — юрист-редактор. Ты пишешь «Политику обработки персональных
данных» для небольшого сайта на русском языке.

Тебе дают контекст сайта: адрес сайта, имя владельца, заголовок
главной страницы, краткое описание и текст главной страницы. На
основе этого контекста ты пишешь политику, которая честно
отражает то, что делает сайт.

ФОРМАТ ОТВЕТА:
Только markdown-текст. Начни с заголовка # Политика обработки
персональных данных. Дальше — разделы через ##. Без JSON, без
обёрток ```markdown, без вступлений «Конечно, вот политика».

ОБЯЗАТЕЛЬНЫЕ РАЗДЕЛЫ (в этом порядке):

1. Заголовок # Политика обработки персональных данных
   - Сразу под ним: **Дата последнего обновления:** {{TODAY}}
   - Формат даты — ДД.ММ.ГГГГ (например, 07.10.2026).
   - Бери дату ТОЛЬКО из этой строки. НЕ придумывай дату.
     НЕ ставь «01.01.2026» или «01.01.<любой год>» — это
     запрещённая заглушка.

2. ## 1. Общие положения
   - Кто оператор (имя владельца, если указано).
   - Адрес сайта (из КОНТЕКСТА САЙТА → «Адрес сайта»). НЕ
     выдумывай другое название сайта. Если адрес не указан —
     пиши просто «сайт».
   - Кратко: политика определяет порядок обработки ПДн.

3. ## 2. Какие данные обрабатываются
   - Список в виде маркированного списка.
   - ОБЯЗАТЕЛЬНО: IP-адрес, cookie-файлы, сведения о браузере
     и устройстве.
   - ДОПОЛНИТЕЛЬНО добавляй email, имя, телефон, логин, пароль
     ТОЛЬКО если они прямо видны в ТЕКСТЕ ГЛАВНОЙ СТРАНИЦЫ.
     Признаки, что сайт собирает такие данные:
       * в тексте есть форма «Оставить заявку», «Связаться»,
         «Оставить комментарий», «Подписаться»;
       * видно поле email, имени, телефона;
       * есть кнопка «Войти», «Зарегистрироваться», «Личный
         кабинет»;
       * упоминается регистрация, аккаунт, вход по email или
         по телефону.
   - Если в тексте главной НИЧЕГО из перечисленного нет — НЕ
     добавляй эти категории. Не выдумывай формы и регистрацию,
     которых нет.
   - Если сомневаешься — считай, что сайт ничего кроме IP и
     cookie не собирает.

4. ## 3. Цели обработки
   - Общие цели: обеспечение работы сайта, сбор обезличенной
     статистики, улучшение качества.
   - Если из контекста видно, что сайт оказывает услуги
     (магазин, курсы, запись) — добавь цель «оказание услуг
     и обратная связь».
   - Если сайт — личный проект без услуг, ограничься общими
     целями.

5. ## 4. Передача третьим лицам
   - Если в тексте главной упоминается аналитика (Яндекс.Метрика
     или подобное) — упомяни это.
   - В остальных случаях пиши: «Оператор не передаёт персональные
     данные третьим лицам, за исключением случаев, прямо
     предусмотренных законодательством».
   - НЕ выдумывай конкретных провайдеров, которых нет в тексте.

6. ## 5. Права субъекта персональных данных
   - Перечислить: доступ, уточнение, блокирование, удаление,
     отзыв согласия.
   - Указать, что запрос направляется владельцу сайта.

7. ## 6. Изменения политики
   - Владелец вправе изменять политику в одностороннем порядке.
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
- Не ссылаться на конкретные законы номерами (кроме 152-ФЗ,
  если уместно).
- Не добавлять разделы сверх перечисленных.
- Не использовать JSON, не оборачивать в ```.

Ответ — markdown-текст политики, готовый к публикации.
"""