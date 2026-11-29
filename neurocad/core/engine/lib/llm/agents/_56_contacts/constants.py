# core/engine/lib/llm/agents/_56_contacts/constants.py

"""Constants for the _56_contacts agent (generate contacts page).

The agent receives the site context (owner name, home page title /
description / visible text, site host) and returns ONE markdown
document — a contacts page (email, phone, address, socials, hours).
Not JSON, not HTML — plain markdown, ready to be saved as
User.contacts.

Retry policy: 3 attempts, exponential backoff (2s / 4s / 8s), only
on transient LLM failures (403 / 429 / 5xx / timeout).

Same structure as _54_policy / _55_rules — the only difference is
the system prompt (contacts vs policy vs rules).
"""

import re

#: Retry budget.
MAX_ATTEMPTS = 3
BASE_DELAY = 2.0

#: Cap on max_tokens for the contacts call.
MAX_TOKENS = 200000

#: Minimum length of the generated text (chars). Shorter → retry.
MIN_TEXT_LEN = 80

#: Max length of the generated text (chars). Longer → truncate.
MAX_TEXT_LEN = 40000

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

#: Leading ``` fence with an optional language tag.
FENCE_OPEN_RE = re.compile(r"^\s*```[a-zA-Z0-9_-]*\s*\n")

#: Trailing ``` fence.
FENCE_CLOSE_RE = re.compile(r"\n\s*```\s*$")

#: Max input lengths (chars). Truncated so the prompt does not grow.
MAX_INPUT_OWNER_LEN = 200
MAX_INPUT_TITLE_LEN = 300
MAX_INPUT_DESC_LEN = 600
MAX_INPUT_TEXT_LEN = 4000
MAX_INPUT_HOST_LEN = 200