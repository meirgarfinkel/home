# SPDX-License-Identifier: AGPL-3.0-or-later
"""Understanding a question before the rest of the answer: its parts (a question with several, each searched
and quoted on its own) and whether it asks "tell me about" something (answered with a list of what the
documents say and a summary).

Common "tell me about" phrasings are spotted by a rule at once, so the list comes with the quotes; the rest by
one short chat-model call, after the quotes are on screen. A short question with nothing to split, and no
conversation before it, skips the call."""

import json
import re
from collections.abc import Callable
from dataclasses import dataclass

from .chat import Chat

MAX_PARTS = 4

_ABOUT = re.compile(
    r"^\s*(?:please\s+)?(?:"
    r"tell\s+me\s+(?:everything\s+|more\s+)?about"
    r"|what\s+do\s+(?:my|the|your)\s+(?:documents|files|docs|papers)\s+say\s+about"
    r"|everything\s+about"
    r"|what\s+do\s+i\s+have\s+(?:on|about)"
    r"|what\s+do\s+you\s+know\s+about"
    r")\s+(?P<subject>.+?)[\s?.!]*$",
    re.I,
)

INSTRUCTIONS = (
    "You read a question someone asks about their own documents and return JSON only, no other text: "
    '{"parts": [...], "about": ...}. '
    '"parts": the separate questions it asks, each rewritten to stand on its own (use the earlier questions, '
    "if any, to say who or what it means); one item when it asks one thing. "
    '"about": when it asks for everything the documents say about someone or something (rather than a '
    "particular fact), that subject in a few words; otherwise null.\n"
    'Example: "How many people are in the Lee family, and their names and ages?" -> '
    '{"parts": ["How many people are in the Lee family?", "What are the names of the Lee family?", '
    '"What are the ages of the Lee family?"], "about": null}\n'
    'Example: "Anything on the cabin?" -> {"parts": ["What do my documents say about the cabin?"], '
    '"about": "the cabin"}'
)


@dataclass
class Understood:
    parts: list[str]  # standalone questions; one: it asks one thing
    about: str | None  # "tell me about": its subject


def about_by_rule(question: str) -> str | None:
    """The subject of a common "tell me about X" phrasing, or None."""
    m = _ABOUT.match(question)
    return m["subject"].strip() if m and m["subject"].strip() else None


_FACT = re.compile(
    r"^\s*(?:how|when|where|who|whom|whose|which|why|if|is|are|am|was|were|do|does|did|can|could|will|would|"
    r"should|shall|may|have|has|what(?:'s|\s+(?:is|are|was|were|does|do|did|will|would|should|can|kind|type|"
    r"time|day|date|year|happens)))\b",
    re.I,
)


def asks_for_a_fact(question: str) -> bool:
    """Whether a question asks for something particular (how much, when, who, is it...): then it's never "tell
    me about", whatever the model says (small models call "If I pay late, how much is the fee?" one)."""
    return bool(_FACT.match(question))


def may_have_parts(question: str) -> bool:
    """Whether a question might ask more than one thing: "and", a comma, a semicolon, or two question marks."""
    return bool(re.search(r"\band\b|[,;]", question, re.I)) or question.count("?") > 1


_GATHER = re.compile(
    r"\b(?:how\s+many|in\s+total|total|altogether|together|combined|added\s+up|add\s+up|sum|average|"
    r"all\s+(?:of\s+)?(?:my|the|our)|everyone|everybody|each|every|both|"
    r"oldest|youngest|biggest|largest|smallest|cheapest|costs?\s+(?:more|less)|more\s+expensive|"
    r"which\s+of\s+(?:the|my|our))\b",
    re.I,
)


def gathers(question: str) -> bool:
    """Whether a question asks about several things at once (a total, a count, an average, the oldest, which
    of them): its answer is often in several files, so the written answer reads the search's best besides the
    quotes."""
    return bool(_GATHER.search(question))


def _json(reply: str) -> dict | None:
    start, end = reply.find("{"), reply.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        got = json.loads(reply[start : end + 1])
    except ValueError:
        return None
    return got if isinstance(got, dict) else None


def understand(chat: Chat, question: str, history: list[str], should_stop: Callable[[], bool]) -> Understood:
    """The question's parts and "tell me about" subject; the question itself, as one part, when the model can't
    say (stopped, or a reply that isn't the JSON asked for)."""
    rule = about_by_rule(question)
    plain = Understood([question], rule)
    if rule or (not history and not may_have_parts(question)):
        return plain
    user = ""
    if history:
        user += "Earlier questions:\n" + "".join(f"- {h.strip()}\n" for h in history) + "\n"
    user += f"Question: {question.strip()}"
    reply = "".join(chat.stream(INSTRUCTIONS, user, 200, should_stop))
    if should_stop():
        return plain
    got = _json(reply)
    if got is None:
        return plain
    parts = [p.strip() for p in got.get("parts") or [] if isinstance(p, str) and p.strip()][:MAX_PARTS]
    about = got.get("about")
    about = about.strip() if isinstance(about, str) and about.strip() and not asks_for_a_fact(question) else None
    if not parts:
        return plain
    return Understood(parts, about)
