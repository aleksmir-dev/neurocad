# core/engine/lib/llm/agents/_02_edit/prompts/_03_patch.py

"""Patch-stage prompt for _02_edit.

Цель — LLM получает mode (из analysis) + выделенный элемент + запрос
пользователя, и возвращает САМ патч:

    {
        "selector": "...",
        "html": "<...>",   # новый outer HTML элемента (или "")
        "css":  "...",     # новые CSS-правила (или "")
    }

Формат зависит от mode:
  - html  → вернуть html (новый outer), css = ""
  - css   → вернуть css, html = "" (или тот же outer, если нужен)
  - svg   → вернуть html с <svg> внутри, css по желанию
  - text  → вернуть html (тот же тег, новый текст), css = ""
  - mixed → вернуть html + css

Для source="panel" (панель эффектов) — правим CSS эффекта:
  - html = ""
  - css  = новый полный CSS эффекта
  - new_id / new_label — опционально (если LLM предлагает rename)

ВАЖНО (chat / css):
  Селекторы в CSS должны быть УНИКАЛЬНЫМИ для выделенного элемента —
  `#id` или `[data-selected-id="..."]`. Классы элемента использовать
  КАТЕГОРИЧЕСКИ ЗАПРЕЩЕНО: класс применяется ко ВСЕМ элементам с этим
  классом на странице, и правка «расползётся» (правка футера перекрасит
  все `.footer__name`). Это правило и в промпте, и в service._stage_patch
  есть safety-net (_reject_global_class_selectors).

СДВИГ / ОТСТУП / ПЕРЕКРЫТИЕ (chat / css):
  Если пользователь просит «сдвинуть вниз/вверх/вправо/влево»,
  «отодвинуть», «налез на блок», «перекрывается», «наложение»,
  «надо чуть сдвинуть» — это ПРО РАСКЛАДКУ, а не про визуальный
  сдвиг. Нужно использовать `margin-top` / `margin-bottom` /
  `padding-top` / `padding-bottom` (для static/relative элементов)
  или `top` / `bottom` / `left` / `right` (для absolute/fixed).
  НЕ использовать `transform: translateY()`.

ОСОБО ВАЖНО (absolute-элементы):
  Если сдвигаемый элемент (или вложенный блок, например
  `.hero__card--float`) — `position: absolute` и у него уже задан
  `bottom` (или `top`), то `margin-top` НЕ сдвигает его. Для
  absolute-элементов используй `top` / `bottom` / `left` / `right`:
    - «сдвинуть вниз»  → bottom: -Npx (или меньше отрицательного);
    - «сдвинуть вверх» → bottom: +Npx (или top: -Npx);
    - «сдвинуть вправо» → left: +Npx (или right: -Npx);
    - «сдвинуть влево»  → left: -Npx (или right: +Npx).
  Пример: `.hero__card--float { position: absolute; bottom: -28px; }`
  «сдвинь вниз» → `[data-selected-id='...'] .hero__card--float { bottom: -40px; }`
  (НЕ margin-top: 24px — для absolute с bottom не работает).
"""

from typing import Optional


class CoreEngineLibLlmAgentsEditPromptsPatch:
    """Stage 3: patch. Сгенерировать сам патч."""

    @classmethod
    def build(
        cls,
        user_prompt: str,
        mode: str,
        selector: str,
        tag: str,
        classes: Optional[list] = None,
        outer_html: str = "",
        current_html: str = "",
        current_css: str = "",
        source: str = "chat",
        effect_id: str = "",
        effect_css: str = "",
        existing_effect_ids: Optional[list] = None,
    ) -> str:
        classes_str = ", ".join(str(c) for c in (classes or [])) if classes else "(нет)"
        outer_block = (outer_html or "").strip() or "(пусто)"
        page_css = (current_css or "").strip() or "(пусто)"
        existing_str = (
            ", ".join(str(x) for x in (existing_effect_ids or []))
            if existing_effect_ids
            else "(нет)"
        )

        # ---- panel: правим CSS эффекта ----
        if source == "panel":
            lines = [
                "Ты — эксперт по CSS-эффектам для конструктора NeuroCad.",
                "",
                "Пользователь редактирует эффект `" + (effect_id or "(без id)") + "` и просит:",
                "«" + user_prompt + "»",
                "",
                "ТЕКУЩИЙ CSS ЭФФЕКТА:",
                "```css",
                (effect_css or "(пусто)").strip(),
                "```",
                "",
                "УЖЕ ЗАНЯТЫЕ ID ЭФФЕКТОВ (не используй их, если предлагаешь rename):",
                existing_str,
                "",
                "ТВОЯ ЗАДАЧА:",
                "Написать новый ПОЛНЫЙ CSS эффекта (заменяет старый).",
                "Если правка меняет СМЫСЛ эффекта (например, «звёзды» → «радуга»),",
                "предложи новый id и label. Иначе оставь их пустыми — эффект",
                "перезапишется на месте.",
                "",
                "ФОРМАТ ОТВЕТА — ТОЛЬКО ВАЛИДНЫЙ JSON:",
                "{\"css\": \".core-engine-lib-word-blocks .fx-... { ... }\", \"new_id\": \"fx-new-slug\", \"new_label\": \"Новое название\"}",
                "",
                "ПРАВИЛА:",
                "1. Поле \"css\" — обязательное. Только CSS, без комментариев /* ... */.",
                "2. Селектор эффекта начинается с \".core-engine-lib-word-blocks .fx-<slug>\".",
                "3. Поле \"new_id\" — опционально. Если указано — должно совпадать с",
                "   ^fx-[a-z0-9][a-z0-9-]{0,63}$ и НЕ быть в списке занятых.",
                "4. Поле \"new_label\" — опционально, до 80 символов.",
                "5. Не добавляй HTML — эффект только CSS.",
                "6. Если не понял запрос — верни старый CSS без изменений.",
                "",
                "Верни ОДИН JSON-объект. Начни с { и закончи }.",
            ]
            return "\n".join(lines)

        # ---- chat: правим выделенный элемент ----
        page_css_short = page_css[:3000] + "..." if len(page_css) > 3000 else page_css

        lines = [
            "Ты — эксперт по HTML/CSS для конструктора NeuroCad.",
            "",
            "Пользователь выделил элемент и просит:",
            "«" + user_prompt + "»",
            "",
            "РЕЖИМ ПРАВКИ: " + (mode or "mixed"),
            "  - html  → изменить структуру, css = \"\"",
            "  - css   → изменить CSS, html = \"\" (или тот же outer)",
            "  - svg   → нарисовать SVG внутри html, css по желанию",
            "  - text  → изменить только текст, html = тот же тег с новым текстом, css = \"\"",
            "  - mixed → изменить и html, и css",
            "",
            "ВЫДЕЛЕННЫЙ ЭЛЕМЕНТ:",
            "- selector: " + (selector or "(без селектора)"),
            "- tag: " + (tag or "(неизвестно)"),
            "- classes: " + classes_str,
            "- outer_html:",
            "```html",
            outer_block,
            "```",
            "",
            "CSS СТРАНИЦЫ (фрагмент, для контекста):",
            "```css",
            page_css_short,
            "```",
            "",
            "ЧТО ВЕРНУТЬ:",
            "",
            "1. \"selector\" — ровно тот же, что во входе.",
            "2. \"html\" — новый outer HTML элемента:",
            "   - тот же корневой тег (те же классы + новые, если нужно);",
            "   - атрибуты — как были (data-*, id — сохрани);",
            "   - в атрибутах ТОЛЬКО одинарные кавычки (class='...'), чтобы не сломать JSON;",
            "   - без <html>, <head>, <body>;",
            "   - без inline style=\"...\" (стили — в css);",
            "   - без <style> внутри html.",
            "   Если mode=\"css\" — можно вернуть пустую строку \"\".",
            "   Если mode=\"text\" — верни тот же тег с новым текстом.",
            "3. \"css\" — НОВЫЕ правила ТОЛЬКО для этого ОДНОГО элемента:",
            "   - КАТЕГОРИЧЕСКИ ЗАПРЕЩЕНО использовать классы элемента",
            "     (.footer__name, .fx-footer-name) — они применяются ко ВСЕМ",
            "     элементам с этим классом на странице, и правка «расползётся»",
            "     на всю страницу;",
            "   - используй ТОЛЬКО уникальные селекторы:",
            "       * id элемента из outer_html (#iwbtp), если он есть;",
            "       * [data-selected-id=\"<selector>\"] — уникальный маркер;",
            "       * комбинацию: #iwbtp[data-selected-id=\"<selector>\"];",
            "   - не трогай :root, body, html, *;",
            "   - без комментариев /* ... */;",
            "   - @keyframes можно, если нужна анимация (имя анимации — уникальное);",
            "   - если mode=\"html\" / \"text\" — css = \"\".",
            "",
            "СДВИГ / ОТСТУП / ПЕРЕКРЫТИЕ (mode=\"css\", ОЧЕНЬ ВАЖНО):",
            "   Если пользователь просит «сдвинуть вниз / вверх / вправо / влево»,",
            "   «отодвинуть», «налез на блок», «перекрывается», «наложение»,",
            "   «надо чуть сдвинуть», «опустить», «поднять» — это ПРО РАСКЛАДКУ,",
            "   а НЕ про визуальный сдвиг.",
            "   - Для static / relative элементов используй margin-top /",
            "     margin-bottom / padding-top / padding-bottom.",
            "   - Для absolute / fixed элементов используй top / bottom /",
            "     left / right. margin на absolute с заданным top/bottom",
            "     НЕ СДВИГАЕТ (если bottom задан — margin-top игнорируется",
            "     в раскладке).",
            "   - НЕ используй transform: translateY() / translateX() —",
            "     transform сдвигает только ВИЗУАЛЬНО, НЕ освобождает место",
            "     в потоке, и «налезание» НЕ исправляется.",
            "   - Если сдвигаешь ВЛОЖЕННЫЙ блок (например, .hero__card--float",
            "     внутри выделенной секции) — проверь в CSS страницы его",
            "     position. Если absolute — двигай bottom (вниз/вверх) или",
            "     left/right (влево/вправо). Если static — margin.",
            "   - Если нужно отодвинуть ВСЁ содержимое секции — padding на",
            "     родителе: [data-selected-id='...'] .hero__visual",
            "     { padding-bottom: 24px; }.",
            "",
            "ПРАВИЛА:",
            "1. Сохраняй существующие классы и data-* атрибуты.",
            "2. Не меняй то, о чём не просили (если просили цвет — не меняй текст).",
            "3. Не добавляй пояснений до/после JSON.",
            "4. Не оборачивай в markdown.",
            "5. Если не понял — верни outer_html как есть, css = \"\".",
            "",
            "ПРИМЕРЫ:",
            "",
            "mode=html, «добавь подпись под кнопкой»:",
            "  {\"selector\": \"#i3eb\", \"html\": \"<div class='card'>...<p class='card__caption'>Новая подпись</p></div>\", \"css\": \"\"}",
            "",
            "mode=css, «закрась жёлтым»:",
            "  {\"selector\": \"#i3eb\", \"html\": \"\", \"css\": \"#i3eb { background-color: #fef3c7; }\"}",
            "  (или, если у элемента нет id:",
            "   {\"selector\": \"sel-abc12345\", \"html\": \"\", \"css\": \"[data-selected-id='sel-abc12345'] { background-color: #fef3c7; }\"})",
            "",
            "mode=css, «блок „Продуктивность“ налез, сдвинь вниз» (float-карточка absolute с bottom):",
            "  {\"selector\": \"sel-abc12345\", \"html\": \"\",",
            "   \"css\": \"[data-selected-id='sel-abc12345'] .hero__card--float { bottom: -12px; }\"}",
            "  (увеличиваем отрицательный bottom → карточка опускается;",
            "   или bottom: 0 / bottom: 12px, если нужно поднять).",
            "  НЕ: margin-top: 24px — для absolute с bottom не работает.",
            "  НЕ: transform: translateY(24px) — визуальный сдвиг, налезание остаётся.",
            "",
            "mode=css, «надо чуть сдвинуть вниз» (обычный static-блок):",
            "  {\"selector\": \"sel-abc12345\", \"html\": \"\",",
            "   \"css\": \"[data-selected-id='sel-abc12345'] { margin-top: 16px; }\"}",
            "",
            "mode=text, «заполни текстом»:",
            "  {\"selector\": \"#i3eb\", \"html\": \"<h2 class='h2'>Заголовок про кофе</h2>\", \"css\": \"\"}",
            "",
            "mode=svg, «нарисуй иконку дождя»:",
            "  {\"selector\": \"#i3eb\", \"html\": \"<div class='card'><svg width='32' height='32' viewBox='0 0 24 24' fill='none' stroke='currentColor'>...</svg></div>\", \"css\": \"\"}",
            "",
            "mode=mixed, «закрась жёлтым и напиши текст»:",
            "  {\"selector\": \"#i3eb\", \"html\": \"<div class='card'><h3>Новый заголовок</h3></div>\", \"css\": \"#i3eb { background-color: #fef3c7; }\"}",
            "",
            "НЕГАТИВНЫЕ ПРИМЕРЫ:",
            "",
            "❌ «налез на блок, сдвинь вниз» → transform: translateY(24px)",
            "   Почему неправильно: transform сдвигает только визуально,",
            "   место в потоке не меняется, налезание остаётся.",
            "   Правильно: margin-top (static) / bottom (absolute).",
            "",
            "❌ «сдвинь вниз float-карточку» → margin-top: 24px",
            "   Почему неправильно: если .hero__card--float — position:",
            "   absolute и bottom задан (например, bottom: -28px),",
            "   margin-top НЕ сдвигает её.",
            "   Правильно: bottom: -40px (или больше отрицательного).",
            "",
            "❌ «отодвинуть блок» → transform: translateY(24px)",
            "   Почему неправильно: то же самое — transform не раскладка.",
            "   Правильно: margin / padding / top / bottom.",
            "",
            "ФОРМАТ ОТВЕТА — ТОЛЬКО ВАЛИДНЫЙ JSON:",
            "{\"selector\": \"...\", \"html\": \"...\", \"css\": \"...\"}",
            "",
            "Верни ОДИН JSON-объект. Начни с { и закончи }.",
        ]
        return "\n".join(lines)