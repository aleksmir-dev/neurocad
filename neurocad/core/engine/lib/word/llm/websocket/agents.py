# core/engine/lib/llm/websocket/agents.py

"""Agent registry for the new lib/llm/ layer.

Not to be confused with the legacy word/llm/agent/* registry. This
module maps the dispatcher-level agent names (what the router
returns in {"agent": ...}) to the agent folder names
(lib/llm/agents/_NN_<name>), and to the human-readable descriptions
that go into the router prompt.

Two purposes:

  1. AGENT_NAMES / AGENT_RUN_NAMES — used by runners.py to map the
     dispatcher-level name to the Run.agent value stored in the DB.
     These tuples mirror each other: "edit" ↔ "_02_edit".

  2. _BRIEF_AGENTS — agents whose service accepts a structured
     `brief` (Run.brief) for a multi-turn dialog. Currently only
     the create_page flow (_05_create) — the rest do not have a
     brief stage.

Note: the router picks names without the _NN_ prefix ("personal",
"create", "edit", "doc", "base", "article", "update"). The
_NN_ prefix is a folder / Run.agent detail, not a wire name.
"""

from typing import Dict


#: hypothesis in PageChat (what _handle_route_question saves).
#: Also used as the wire-name in router responses.
AGENT_NAMES = (
    "create",        # _05_create
    "personal",      # _04_personal
    "edit",          # _02_edit
    "doc",           # _06_doc
    "base",          # _07_base
    "article",       # _08_article
    "update",        # _09_update
)


#: Run.agent in DB (folder prefix of the agent).
AGENT_RUN_NAMES = (
    "_05_create",
    "_04_personal",
    "_02_edit",
    "_06_doc",
    "_07_base",
    "_08_article",
    "_09_update",
)


#: Wire-name → Run.agent (folder prefix). Used by runners.py.
AGENT_WIRE_TO_RUN: Dict[str, str] = dict(zip(AGENT_NAMES, AGENT_RUN_NAMES))


#: Run.agent → wire-name. Used by dispatch for continuation.
AGENT_RUN_TO_WIRE: Dict[str, str] = dict(zip(AGENT_RUN_NAMES, AGENT_NAMES))


#: Agents whose service accepts a structured `brief` (Run.brief)
#: for a multi-turn dialog. Currently only the create-page flow.
#: Passing brief to any other agent would raise TypeError, because
#: their service.generate(...) has no such parameter.
_BRIEF_AGENTS = frozenset({"_05_create"})


#: Human-readable descriptions that go into the router prompt.
#: Keep them short: one sentence each. The router model sees all of
#: them at once, and too much prose makes it drift.
AGENT_DESCRIPTIONS: Dict[str, str] = {
    "none": (
        "Запрос не связан с созданием или правкой страницы: анекдоты, "
        "погода, политика, математика, посторонние разговоры."
    ),
    "personal": (
        "Создать ПЕРСОНАЛЬНУЮ страницу (сайт-визитку, портфолио) с нуля."
    ),
    "create": (
        "Создать ЛЕНДИНГ (страницу про бизнес, продукт, услугу или "
        "событие) с нуля."
    ),
    "edit": (
        "ПРАВКА УЖЕ ВЫДЕЛЕННОГО элемента на странице. Требует "
        "«выделен элемент: да» в состоянии редактора."
    ),
    "doc": (
        "Создать страницу-ДОКУМЕНТАЦИЮ (справочник) с нуля: инструкция, "
        "API-референс, FAQ, руководство пользователя."
    ),
    "base": (
        "Создать БАЗОВЫЙ ШАБЛОН (каркас сайта: шапка, меню, подвал) "
        "с нуля."
    ),
    "article": (
        "Создать СТАТЬЮ (лонгрид, текстовая страница) с нуля."
    ),
    "update": (
        "ОБНОВИТЬ ВСЮ СТРАНИЦУ: сменить палитру, шрифты, эффекты сразу "
        "во всех секциях, переписать тексты везде. НЕ требует выделения."
    ),
}