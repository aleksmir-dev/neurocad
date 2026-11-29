# core/engine/lib/llm/agents/_57_name/service.py

"""Name-generation service for _57_name.

The LLM generates a short title and a short description for a page,
based on the current title / description and the visible page text.
JSON output: {"title": "...", "description": "..."}.

Length policy
-------------
MAX_TITLE_LEN / MAX_DESC_LEN are HARD limits: the model must never
return longer strings. The prompt asks for FINISHED phrases within
these limits (no "…", no mid-word truncation, shorten the IDEA, not
the string).

As a safety net for the rare case the model ignores the prompt, we
CLIP in _parse_response at a word boundary — WITHOUT ellipsis. The
result must look like a finished phrase (last char is a letter/digit),
not a truncated one. _validate then only checks MIN_* (and,
defensively, MAX_* — which should never trigger anymore).

Same retry policy as _54_policy / _55_rules / _56_contacts:
3 attempts, exponential backoff (2s / 4s / 8s), only on transient
LLM failures (403 / 429 / 5xx / timeout).

Returns:
    {"title": "...", "description": "...", "error": None}  — success
    {"title": None, "description": None, "error": "<reason>"} — failure
"""

import asyncio
import json
import re
from typing import Any, Dict, List, Optional, Tuple

from neurocad.utils.log import Log

from .constants import (
    BASE_DELAY,
    FENCE_CLOSE_RE,
    FENCE_OPEN_RE,
    MAX_ATTEMPTS,
    MAX_DESC_LEN,
    MAX_TITLE_LEN,
    MIN_DESC_LEN,
    MIN_TITLE_LEN,
    RETRY_MARKERS,
    TRAILING_PUNCT_RE,
)
from .prompt import build_system_prompt, build_user_message

_FALLBACK_LOG = Log()


class CoreEngineLibLlmAgentsNameService:
    """Generate title + description for a page (name mode)."""

    # ------------------------------------------------------------------ #
    # public entry point
    # ------------------------------------------------------------------ #
    @classmethod
    async def generate(
        cls,
        *,
        provider: Any,
        page_title: str = "",
        page_desc: str = "",
        page_text: str = "",
        site_host: str = "",
        history: Optional[List[Dict[str, Any]]] = None,
        emit: Optional[Any] = None,
        log: Optional[Log] = None,
    ) -> Dict[str, Any]:
        """Generate one title + description."""
        log = log or _FALLBACK_LOG

        if emit:
            await emit({
                "type": "step",
                "step": "name",
                "message": "Придумываю название и описание...",
            })

        system_prompt = build_system_prompt()
        user_content = build_user_message(
            page_title=page_title,
            page_desc=page_desc,
            page_text=page_text,
            site_host=site_host,
        )

        messages: List[Dict[str, Any]] = [
            {"role": "system", "content": system_prompt},
        ]
        for m in (history or []):
            role = m.get("role")
            content = m.get("content")
            if role in ("user", "assistant") and content:
                messages.append({"role": role, "content": str(content)})
        messages.append({"role": "user", "content": user_content})

        last_error = ""
        title: Optional[str] = None
        description: Optional[str] = None
        attempt = 0

        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                raw = await provider.generate_completion(
                    messages, max_tokens=200000,
                )
            except Exception as e:
                last_error = f"LLM error: {e}"
                await log.log_warning(
                    target="llm._57_name",
                    message=(
                        f"attempt {attempt}/{MAX_ATTEMPTS} failed: "
                        f"{last_error}"
                    ),
                )
            else:
                title, description = cls._parse_response(raw)
                ok, reason = cls._validate(title, description)
                if ok:
                    break
                last_error = reason
                await log.log_warning(
                    target="llm._57_name",
                    message=(
                        f"attempt {attempt}/{MAX_ATTEMPTS}: "
                        f"{last_error}"
                    ),
                )
                title = None
                description = None

            if not any(marker in last_error for marker in RETRY_MARKERS):
                break

            if attempt < MAX_ATTEMPTS:
                delay = BASE_DELAY * (2 ** (attempt - 1))
                await log.log_info(
                    target="llm._57_name",
                    message=f"retry in {delay}s",
                )
                await asyncio.sleep(delay)

        if not title or not description:
            await log.log_error(
                target="llm._57_name",
                message=(
                    f"failed after {attempt} attempt(s): "
                    f"{last_error}"
                ),
            )
            return {
                "title": None,
                "description": None,
                "error": last_error or "no content",
            }

        await log.log_info(
            target="llm._57_name",
            message=f"ok, title={len(title)} chars, desc={len(description)} chars",
        )
        return {
            "title": title,
            "description": description,
            "error": None,
        }

    # ------------------------------------------------------------------ #
    # parse
    # ------------------------------------------------------------------ #
    @staticmethod
    def _strip_markdown_fences(text: str) -> str:
        """Strip leading / trailing ``` fences (with optional language)."""
        s = str(text or "").strip()
        s = FENCE_OPEN_RE.sub("", s)
        s = FENCE_CLOSE_RE.sub("", s)
        return s.strip()

    @staticmethod
    def _clip(s: Optional[str], max_len: int) -> Optional[str]:
        """Clip a string to max_len chars at a WORD BOUNDARY — no ellipsis.

        Guarantees len(result) <= max_len. If the string is already
        short enough — returns as-is (stripped).

        If clipping is needed:
          - trim to max_len chars;
          - cut at the last space so a word is not split mid-letter;
          - strip trailing punctuation (",", ";", ":", ".", "…",
            "—", "–", "-", whitespace) so the result ends on a
            letter/digit, like a finished phrase.
        If no space exists (a single long word), hard-cut to max_len
        and strip trailing punctuation.

        The result does NOT contain "…": the prompt already asks the
        model for finished phrases, and this method's job is to keep
        the LIMIT, not to signal truncation.
        """
        if not s:
            return s
        s = str(s).strip()
        if len(s) <= max_len:
            return s

        cut = s[:max_len].rstrip()
        sp = cut.rfind(" ")
        if sp > 0:
            cut = cut[:sp].rstrip()

        cut = TRAILING_PUNCT_RE.sub("", cut).rstrip()
        if not cut:
            cut = s[:max_len].strip()
        return cut

    @classmethod
    def _parse_response(cls, raw: str) -> Tuple[Optional[str], Optional[str]]:
        """Parse the LLM response into (title, description)."""
        if not raw:
            return (None, None)

        s = cls._strip_markdown_fences(raw)

        data = cls._try_json(s)

        if data is None:
            start = s.find("{")
            end = s.rfind("}")
            if start != -1 and end != -1 and end > start:
                data = cls._try_json(s[start:end + 1])

        if not isinstance(data, dict):
            return (None, None)

        title = data.get("title")
        description = data.get("description")

        title = str(title).strip() if title else None
        description = str(description).strip() if description else None

        title = cls._clip(title, MAX_TITLE_LEN)
        description = cls._clip(description, MAX_DESC_LEN)

        return (title, description)

    @staticmethod
    def _try_json(text: str) -> Optional[dict]:
        try:
            data = json.loads(text)
        except Exception:
            return None
        return data if isinstance(data, dict) else None

    # ------------------------------------------------------------------ #
    # validate
    # ------------------------------------------------------------------ #
    @staticmethod
    def _validate(
        title: Optional[str],
        description: Optional[str],
    ) -> Tuple[bool, str]:
        """Check lengths and basic sanity. Returns (ok, reason)."""
        if not title:
            return (False, "empty title")
        if not description:
            return (False, "empty description")

        title = title.strip()
        description = description.strip()

        if len(title) < MIN_TITLE_LEN:
            return (False, f"title too short ({len(title)} chars)")

        if len(description) < MIN_DESC_LEN:
            return (False, f"description too short ({len(description)} chars)")

        if len(title) > MAX_TITLE_LEN:
            return (False, f"title too long ({len(title)} chars)")
        if len(description) > MAX_DESC_LEN:
            return (False, f"description too long ({len(description)} chars)")

        return (True, "")