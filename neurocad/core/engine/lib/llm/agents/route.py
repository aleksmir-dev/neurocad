# core/engine/lib/llm/agents/route.py

"""
Aggregator router for all LLM agents.

Mounted under /core/engine/lib/llm/agents (the parent llm/route.py
includes this with prefix="/agents").

Each agent's own router lives next to its service.py / prompt.py:

  agents/_01_router/route.py
  agents/_02_edit/route.py
  ...
  agents/_57_name/route.py

Folder numbering (final, after the post-22.10 renumbering):

  01  router         — chat router (pick agent / ask question)
  02  edit           — edit the selected element
  03  none           — polite refusal (canned)
  04  personal       — personal portfolio page
  05  create         — landing (business / product / event)
  06  doc            — documentation page
  07  base           — base template (header / menu / footer)
  08  article        — article (longread)
  09  update         — update the whole page
  50  logo           — logo generator (HTTP)
  51  effect         — new CSS effect (WS create_effect)
  52  effect_edit    — edit CSS effect (WS effect_edit)
  53  effect_rename  — rename CSS effect (WS effect_rename)
  54  policy         — privacy policy (HTTP)
  55  rules          — terms of service (HTTP)
  56  contacts       — contacts (HTTP)
  57  name           — page title + description (HTTP)

To add a new agent with an HTTP endpoint:

  1. Create agents/_NN_<name>/route.py with
         router = APIRouter(prefix="/_NN_<name>", ...)
  2. Import it below and add router.include_router(...).
  3. Update the numbering in this docstring and the comment blocks.
"""

from fastapi import APIRouter

# ── Chat agents (01–49) ──────────────────────────────────────────────
from ._01_router.route import router as router_router
from ._02_edit.route import router as edit_router
from ._03_none.route import router as none_router
from ._04_personal.route import router as personal_page_router
from ._05_create.route import router as create_page_router
# from ._06_doc.route import router as doc_router                  # TODO: _06_doc
# from ._07_base.route import router as base_router                # TODO: _07_base
# from ._08_article.route import router as article_router          # TODO: _08_article
# from ._09_update.route import router as update_router            # TODO: _09_update

# ── Independent agents (50–99) ───────────────────────────────────────
from ._50_logo.route import router as generate_logo_router
# from ._51_effect.route import router as effect_router            # TODO: _51_effect
# from ._52_effect_edit.route import router as effect_edit_router  # TODO: _52_effect_edit
# from ._53_effect_rename.route import router as effect_rename_router  # TODO: _53_effect_rename
# from ._54_policy.route import router as policy_router            # TODO: _54_policy
# from ._55_rules.route import router as rules_router              # TODO: _55_rules
# from ._56_contacts.route import router as contacts_router        # TODO: _56_contacts
# from ._57_name.route import router as name_router                # TODO: _57_name

router = APIRouter(prefix="/agents", tags=["core/engine/lib/llm/agents"])

# ── Chat agents (01–49) ──────────────────────────────────────────────
router.include_router(router_router)
router.include_router(edit_router)
router.include_router(none_router)
router.include_router(personal_page_router)
router.include_router(create_page_router)
# router.include_router(doc_router)                  # TODO: _06_doc
# router.include_router(base_router)                 # TODO: _07_base
# router.include_router(article_router)              # TODO: _08_article
# router.include_router(update_router)               # TODO: _09_update

# ── Independent agents (50–99) ───────────────────────────────────────
router.include_router(generate_logo_router)
# router.include_router(effect_router)               # TODO: _51_effect
# router.include_router(effect_edit_router)          # TODO: _52_effect_edit
# router.include_router(effect_rename_router)        # TODO: _53_effect_rename
# router.include_router(policy_router)               # TODO: _54_policy
# router.include_router(rules_router)                # TODO: _55_rules
# router.include_router(contacts_router)             # TODO: _56_contacts
# router.include_router(name_router)                 # TODO: _57_name