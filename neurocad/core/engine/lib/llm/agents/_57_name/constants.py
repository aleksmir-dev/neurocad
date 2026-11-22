# core/engine/lib/llm/agents/_57_name/constants.py

"""Constants for the _57_name agent (generate page title + description).

The LLM receives the page context (current title / description /
visible text / site host) and returns a short title and a short
description. JSON output: {"title": "...", "description": "..."}.

Length policy (v2)
------------------
MAX_TITLE_LEN = 40, MAX_DESC_LEN = 80 — HARD limits. The prompt asks
the model for FINISHED phrases within these limits (no "…", no
mid-word truncation, shorten the IDEA, not the string). The service
clips defensively at a word boundary WITHOUT ellipsis as a safety
net — the result must look like a finished phrase (last char is a
letter/digit), not a truncated one.

Retry policy: same as _54_policy / _55_rules / _56_contacts.
"""

import re

#: Retry budget.
MAX_ATTEMPTS = 3
BASE_DELAY = 2.0

#: Error markers that indicate a transient failure worth retrying.
RETRY_MARKERS = (
    "403",
    "429",
    "500",
    "502",
    "503",
    "504",
    "timeout",
    "timed out",
    "Timeout",
)

#: Max title length (chars) — HARD.
MAX_TITLE_LEN = 40

#: Max description length (chars) — HARD.
MAX_DESC_LEN = 80

#: Minimum title / description length — shorter → retry.
MIN_TITLE_LEN = 3
MIN_DESC_LEN = 10

#: Leading ``` fence with an optional language tag.
FENCE_OPEN_RE = re.compile(r"^\s*```[a-zA-Z0-9_-]*\s*\n")

#: Trailing ``` fence.
FENCE_CLOSE_RE = re.compile(r"\n\s*```\s*$")

#: Trailing punctuation to strip after clipping. We do not want
#: "Кофейня «Утро» —" as a title. Only strips pure punctuation /
#: dashes at the very end (not letters / digits).
TRAILING_PUNCT_RE = re.compile(r"[\s,;:.…—–\-]+$")