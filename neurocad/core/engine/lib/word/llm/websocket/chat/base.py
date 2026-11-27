# core/engine/lib/llm/websocket/chat/base.py

"""
ChatMixin — агрегатор всех чат-агентов (через миксины).

Собирает:

  PersonalMixin  — _run_agent_04_personal
  EditMixin      — _run_agent_02_edit
  CreateMixin    — _run_agent_05_create + _section_payload
  DocMixin       — _run_agent_06_doc + _section_payload_doc
  BaseMixin      — _run_agent_07_base + _section_payload_base
  ArticleMixin   — _run_agent_08_article + _section_payload_article
  UpdateMixin    — _run_agent_09_update + _section_payload_update

DispatchMixin наследует ChatMixin и добавляет BalanceMixin / FxMixin,
поэтому endpoint.py / base.py НЕ меняются: self._run_agent_* доступны
через MRO.

Имена модулей — с ведущим подчёркиванием (`_02_edit.py`), чтобы
обычный `from ._02_edit import EditMixin` работал без importlib
(Python разрешает `_` в начале имени модуля, а цифру после `_` — да).
"""

from ._02_edit import EditMixin
from ._04_personal import PersonalMixin
from ._05_create import CreateMixin
from ._06_doc import DocMixin
from ._07_base import BaseMixin
from ._08_article import ArticleMixin
from ._09_update import UpdateMixin


class ChatMixin(
    PersonalMixin,
    EditMixin,
    CreateMixin,
    DocMixin,
    BaseMixin,
    ArticleMixin,
    UpdateMixin,
):
    """Run methods for chat agents (04/02/05/06/07/08/09)."""

    pass