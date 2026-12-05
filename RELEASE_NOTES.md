# RELEASE-NOTES.md

## neurocad 1.0.42

Release date: 2026-12-05

---

### English

- **Fixed a blocker that made signup impossible on common laptops.** The submit button «Зарегистрироваться» could not be clicked on 1024x600, 1280x720 and 1366x768 screens. The form was capped at `max-height: 70vh` inside a block sized `height: 100%`: its content is taller than that cap, so the button slid below the visible area and landed under the site footer — `document.elementFromPoint` at the button's centre returned `core-engine-lib-base-footer-inner`, not the button. The wrapper now sizes with `flex: 1 1 auto` plus `min-height: 0`, centres with `justify-content: safe center` (which does not clip the top when content overflows) and owns the scrolling; the form itself no longer has a height cap. Verified in a real browser (Chromium, Playwright) at 1024x600, 1280x720, 1366x768, 1440x900, 1920x1080 and 390x844 — the button is reachable on all six.
- **`LLM_MOCK` now defaults to `0` in `.env.example`.** One production instance shipped with `LLM_MOCK=1`, and the mock provider only knows the three legacy prompts («архитектор», «редактор контента», «дизайнер»); for anything else it returns `{"error": "unknown prompt"}`. The chat router therefore received no `agent` and no `question`, and the editor answered that it could not determine the agent — while nothing in the logs pointed at the mock. The example file now explains why this flag must stay at `0` in production.
- **`DEEPSEEK_MAX_OUTPUT_TOKENS` raised from 12000 to 200000** in `.env.example`. At 12000 the base layout of an eight-section page is cut off mid-JSON, and the agent fails with «Unterminated string».

### Русский

- **Исправлен блокер, из-за которого на обычных ноутбуках нельзя было зарегистрироваться.** Кнопку «Зарегистрироваться» невозможно было нажать на экранах 1024x600, 1280x720 и 1366x768. Форма была ограничена `max-height: 70vh` внутри блока с `height: 100%`: её содержимое выше этого ограничения, поэтому кнопка уезжала за видимую область и оказывалась под футером сайта — `document.elementFromPoint` в центре кнопки возвращал `core-engine-lib-base-footer-inner`, а не саму кнопку. Теперь обёртка растягивается через `flex: 1 1 auto` плюс `min-height: 0`, центрируется `justify-content: safe center` (не срезает верх при переполнении) и сама отвечает за прокрутку; у формы ограничение по высоте убрано. Проверено в реальном браузере (Chromium, Playwright) на 1024x600, 1280x720, 1366x768, 1440x900, 1920x1080 и 390x844 — кнопка доступна во всех шести случаях.
- **`LLM_MOCK` теперь по умолчанию `0` в `.env.example`.** На одном из продакшен-серверов стоял `LLM_MOCK=1`, а мок-провайдер знает только три старых промпта («архитектор», «редактор контента», «дизайнер»); на всё остальное он отвечает `{"error": "unknown prompt"}`. Роутер чата поэтому не получал ни `agent`, ни `question`, и редактор сообщал, что не смог определить агента — при этом в логах ничего не указывало на заглушку. Теперь в примере конфигурации объяснено, почему в продакшене этот флаг обязан оставаться `0`.
- **`DEEPSEEK_MAX_OUTPUT_TOKENS` поднят с 12000 до 200000** в `.env.example`. На 12000 базовый макет страницы из восьми секций обрезается посреди JSON, и агент падает с «Unterminated string».
