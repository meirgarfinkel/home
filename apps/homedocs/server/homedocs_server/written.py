# SPDX-License-Identifier: AGPL-3.0-or-later
"""The written answer: worked out by the chat model from the quoted passages only, after the quotes are on
screen, and labelled so (ADR 0026: the quotes are the answer of record). Ported from 0.13's answer.py.

1. The prompt: the best quoted passages that fit in the budget (pick()), numbered, with their file and place;
   the question, its parts when it has several, and the conversation's earlier questions. The model is told to
   answer from the passages alone; when they don't hold the answer it says "Not in your files." and what they
   do say. (An answer it follows with "Not in your files." and doubts is kept, the doubts dropped: in 0.13's
   eval they were wrong far more often than the answer.) It isn't asked to cite: small models cite wrongly.
2. It streams in, a piece at a time, each sum the model writes out worked out by the app (fix_sums()).
3. What backs each sentence: the passage sentence holding most of its words, or closest in meaning (the
   embedder); a sentence nothing backs is marked on the page, or dropped (config.UNSUPPORTED).
"""

import ast
import re
import time
from collections.abc import Callable
from dataclasses import dataclass, field

from . import config, store
from .chat import Chat
from .quote import sentences
from .search import Result

NOT_FOUND = "Not in your files."

# Kept plain: in 0.13 each further rule was tried on its own with Qwen3.5-2B and kept only if the eval's
# tuning score rose (only the arithmetic one did).
INSTRUCTIONS = (
    "You answer questions using only the numbered passages below, which come from the user's own files. "
    "Answer in one to three short sentences, using only facts stated in the passages. "
    "If the question needs arithmetic, work it out from the passages' numbers and give the result. "
    f'If the passages don\'t answer the question, reply "{NOT_FOUND}" and then say in one sentence what they '
    "do say about it, if anything."
)
GATHER_INSTRUCTIONS = (
    "When the question asks for a count, a total, an average, or which one is the oldest, biggest or cheapest: "
    "first list each thing it asks about, one per line, with its number from the passages, leaving out "
    "anything that isn't what it asks about (if it asks about children, leave out the adults). Check what "
    "each amount is for, such as a month, six months or a year, and change it to the period asked before "
    "adding. Then write the sum out (like 4 + 13 + 10 = 27) and give the result."
)
PARTS_INSTRUCTIONS = "When the question has several numbered parts, answer each part, in order, in a sentence or two."
SUMMARY_INSTRUCTIONS = (
    "Summarise what the numbered passages below, from the user's own files, say about what the user asks. "
    "Write three to six short sentences, using only facts stated in the passages; put the most useful facts "
    "first (who, what, when, how much). "
    f'If the passages say nothing about it, reply "{NOT_FOUND}"'
)


@dataclass
class Backing:
    """One sentence of the written answer and what backs it."""

    start: int  # where it is in the answer's text
    end: int
    passage: int | None = None  # the backing passage: its place in Written.passages, or None
    span: tuple[int, int] | None = None  # the backing sentence's place in that passage's text
    checked: bool = True  # False: nothing in it to check (like "Yes.")
    strength: float = 0.0


@dataclass
class Written:
    text: str
    sentences: list[Backing]
    passages: list[Result]  # the ones the model read, in the prompt's order
    seconds: float = 0.0  # from the start of writing to the end
    first_word: float | None = None  # from the start of writing to the first word
    words: int = field(default=0)


# --- the prompt -------------------------------------------------------------------------------------------


def pick(results: list[Result], budget: int) -> list[Result]:
    """The passages the model reads: the best ones that fit in BUDGET characters, in order. One that doesn't
    fit is passed over (a shorter one after it may still fit); the first is always read, cut to fit if it must
    be."""
    picked, room = [], budget
    for r in results:
        if not picked or len(r.text) <= room:
            picked.append(r)
            room -= len(r.text)
    return picked


def prompt(
    question: str,
    passages: list[Result],
    history: list[str] | None = None,
    parts: list[str] | None = None,
    summary: bool = False,
    gather: bool = False,
) -> tuple[str, str]:
    """(system, user): the instructions, the same every time (the model keeps them read), and the rest."""
    budget = config.SUMMARY_CHARS if summary else config.ANSWER_CHARS
    system = SUMMARY_INSTRUCTIONS if summary else INSTRUCTIONS
    parts = parts if parts and len(parts) > 1 else []
    if parts:
        system += " " + PARTS_INSTRUCTIONS
    if gather and not summary and config.GATHER_RULES:
        system += " " + GATHER_INSTRUCTIONS
    blocks = []
    for i, r in enumerate(pick(passages, budget), 1):
        where = f" — {r.where()}" if r.where() else ""
        text = r.text if len(r.text) <= budget else r.text[:budget] + " …"
        blocks.append(f"[{i}] {r.name}{where}\n{text}")
    user = "Passages:\n\n" + "\n\n".join(blocks) + "\n\n"
    if history:
        user += "Earlier questions in this conversation:\n" + "".join(f"- {h.strip()}\n" for h in history) + "\n"
    if parts:
        user += "Parts:\n" + "".join(f"{i}. {p.strip()}\n" for i, p in enumerate(parts, 1)) + "\n"
    user += f"Question: {question.strip()}"
    return system, user


# --- tidying ----------------------------------------------------------------------------------------------

# the model saying "Not in your files." in its own words, about the passages (or files, documents) themselves:
# "...is not provided in the passages", "The provided passages do not state...". ("The policy does not cover
# it" is an answer, not this.)
_SOURCES = r"(?:provided\s+|given\s+)?(?:passages?|files?|documents?)"
_NO_ANSWER = re.compile(
    rf"\b(?:not|n't)\s+(?:\w+\s+)?(?:provided|specified|mentioned|stated|given|included|found|listed)\s+in\s+"
    rf"(?:the|your)\s+{_SOURCES}|\b(?:the|your)\s+{_SOURCES}\s+(?:do\s+not|does\s+not|don't|doesn't)\s+"
    r"(?:say|mention|state|specify|contain|include|provide|give|list)",
    re.I,
)


def is_not_found(text: str) -> bool:
    """The passages don't answer the question directly: the text starts with "Not in your files.", ends with it,
    or its first sentence says the passages don't hold the answer."""
    text = text.strip()
    key = NOT_FOUND.lower().rstrip(".")
    if text.lower().startswith(key) or text.lower().rstrip(". ").endswith(key):
        return True
    first = re.split(r"(?<=[.!?])\s+", text, maxsplit=1)[0]
    return bool(_NO_ANSWER.search(first))


def tidy(text: str) -> str:
    """The model's answer, cleaned. When the passages don't answer it directly, it starts with "Not in your
    files." and keeps what the model wrote about them; one that says so in its own words gets it put in front.
    An answer followed by "Not in your files." and doubts about it is kept without them."""
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text).strip()  # (Markdown bold: shown as plain text)
    at = text.find(NOT_FOUND)
    if at > 0:
        text = text[:at].strip()
    if not is_not_found(text):
        return fix_sums(text)
    key = NOT_FOUND.lower().rstrip(".")
    body = text
    if body.lower().startswith(key):
        body = body[len(key) :].lstrip(".:;,!— -")
    body = fix_sums(body.strip())
    return f"{NOT_FOUND} {body[:1].upper()}{body[1:]}" if body.strip(". ") else NOT_FOUND


# --- arithmetic -------------------------------------------------------------------------------------------
# Small models find the right numbers but add them up wrong ("$300 + ($35 × 12) = $460"), so the app does the
# arithmetic the model writes out, and puts its own result in place of the model's.

_NUM = r"\$?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?%?"
_OP = r"\s*[+×x*/÷]\s*|\s+[-−–]\s+"  # (a minus needs spaces: "2022-2025" and "555-0175" aren't sums)
_SUM = re.compile(rf"(?<![\w$.,])(?P<expr>\(*\s*{_NUM}(?:\s*\)*(?:{_OP})\(*\s*{_NUM})+\s*\)*)\s*=\s*(?P<result>{_NUM})")
_TO_PY = str.maketrans({"×": "*", "x": "*", "÷": "/", "−": "-", "–": "-"})


def _value(expr: str, percent_of: bool) -> float | None:
    """What the written-out sum comes to (None if it isn't one Python can work out safely). percent_of:
    "10%" is a tenth (of an amount), not ten (percents added up)."""
    expr = re.sub(r"(\d+(?:\.\d+)?)%", r"(\1/100)" if percent_of else r"\1", expr.replace("$", "").replace(",", ""))
    expr = expr.translate(_TO_PY)
    while expr.count("(") > expr.count(")") and expr.lstrip().startswith("("):
        expr = expr.lstrip()[1:]
    while expr.count(")") > expr.count("(") and expr.rstrip().endswith(")"):
        expr = expr.rstrip()[:-1]
    try:
        tree = ast.parse(expr, mode="eval")
    except SyntaxError:
        return None
    allowed = (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Constant, ast.Add, ast.Sub, ast.Mult, ast.Div, ast.USub)
    if not all(isinstance(n, allowed) for n in ast.walk(tree)):
        return None
    try:
        return float(eval(compile(tree, "sum", "eval"), {"__builtins__": {}}))  # (numbers and + - × / only)
    except ZeroDivisionError:
        return None


def _written(value: float, like: str, commas: bool) -> str:
    """value written the way the model wrote its result (like): "$" and "%" kept, cents for money."""
    money, pct = like.startswith("$"), like.endswith("%")
    rounded = round(value, 2)
    if rounded == int(rounded):
        digits = f"{int(rounded):,}" if commas else str(int(rounded))
    elif money:
        digits = f"{rounded:,.2f}" if commas else f"{rounded:.2f}"
    else:
        digits = (f"{rounded:,.2f}" if commas else f"{rounded:.2f}").rstrip("0")
    sign, digits = ("-", digits[1:]) if digits.startswith("-") else ("", digits)
    return f"{sign}{'$' if money else ''}{digits}{'%' if pct else ''}"


def fix_sums(text: str) -> str:
    """text with each written-out sum's result ("... = $460") replaced by what it comes to, in the same style;
    a later mention of the same wrong result is corrected too. Each sum sees the ones before it corrected."""
    at = 0
    while m := _SUM.search(text, at):
        old = m["result"]
        value = _value(m["expr"], percent_of=not old.endswith("%"))
        if value is None:
            at = m.end()
            continue
        new = _written(value, old, commas="," in m[0] or abs(value) >= 10_000)
        if new == old:
            at = m.end()
            continue
        head, tail = text[: m.start("result")], text[m.end("result") :]
        tail = re.sub(rf"(?<![\w$.,]){re.escape(old)}(?![\d%]|[.,]\d)", new, tail)
        text = head + new + tail
        at = len(head) + len(new)
    return text


# --- what backs each sentence -----------------------------------------------------------------------------

_FILLER = frozenset({"yes", "no", "ok", "okay", "sure"})  # (a "Yes." on its own has nothing to check)


def _stem(w: str) -> str:
    for suffix in ("ing", "ed", "es", "s"):
        if len(w) > 4 and w.endswith(suffix):
            return w[: -len(suffix)]
    return w


def words(text: str) -> set[str]:
    """The words worth matching: lower case, roughly stemmed, common words left out ("$500" and "16x25x1"
    stay whole)."""
    text = re.sub(r"'s\b", "", text.lower().replace("’", "'"))
    found = re.findall(r"[a-z0-9$][a-z0-9$.,\-/]*[a-z0-9]|[a-z0-9]", text)
    return {_stem(w.replace(",", "")) for w in found if w not in store.COMMON and w not in _FILLER}


def find_sources(text: str, passages: list[Result], embedder=None, question: str = "") -> list[Backing]:
    """What backs each sentence of text: the passage sentence holding SUPPORT_WORDS of its words, or this close
    in meaning (SUPPORT_MEANING), best first; nothing if none does. embedder None: words only. The question's
    own words are left out of each sentence's (when anything is left): repeating the question needs no
    source."""
    claims = [Backing(s, e) for s, e in sentences(text)]
    if claims and text.startswith(NOT_FOUND):
        claims[0].checked = False
    cands = [(i, s, e) for i, r in enumerate(passages) for s, e in sentences(r.text) if e - s > 3]
    asked = words(question)
    claim_words = [(w - asked) or w for w in (words(text[c.start : c.end]) for c in claims)]
    cand_words = [words(passages[i].text[s:e]) for i, s, e in cands]
    meaning = None
    if embedder is not None and cands and claims:
        vecs = embedder.embed([text[c.start : c.end] for c in claims] + [passages[i].text[s:e] for i, s, e in cands])
        meaning = vecs[len(claims) :] @ vecs[: len(claims)].T  # [candidate, claim]
    for k, (claim, cw) in enumerate(zip(claims, claim_words, strict=True)):
        if not claim.checked or not cw:
            claim.checked = False
            continue
        best, best_key = None, None
        for j, ((i, s, e), sw) in enumerate(zip(cands, cand_words, strict=True)):
            share = len(cw & sw) / len(cw)
            cos = float(meaning[j, k]) if meaning is not None else 0.0
            if share >= config.SUPPORT_WORDS or cos >= config.SUPPORT_MEANING:
                key = share + cos
                if best_key is None or key > best_key:
                    best, best_key = (i, s, e), key
        if best:
            claim.passage, claim.span, claim.strength = best[0], (best[1], best[2]), best_key
    return claims


# --- writing ----------------------------------------------------------------------------------------------


def write(
    chat: Chat,
    question: str,
    passages: list[Result],
    *,
    history: list[str] | None = None,
    parts: list[str] | None = None,
    summary: bool = False,
    gather: bool = False,
    embedder=None,
    should_stop: Callable[[], bool] = lambda: False,
    on_text: Callable[[str], None] = lambda text: None,
) -> Written | None:
    """The written answer, with on_text(the text so far) as it's written; None if stopped. chat.ChatOff passes
    through (the caller says why on the page)."""
    start = time.perf_counter()
    read = pick(passages, config.SUMMARY_CHARS if summary else config.ANSWER_CHARS)
    system, user = prompt(question, read, history, parts, summary, gather)
    tokens = config.SUMMARY_TOKENS if summary else config.ANSWER_TOKENS
    got: list[str] = []
    first = None
    for piece in chat.stream(system, user, tokens, should_stop):
        if first is None and piece.strip():
            first = time.perf_counter() - start
        got.append(piece)
        so_far = "".join(got)
        if so_far.find(NOT_FOUND) > 0:  # an answer, then doubts about it: tidy() drops them, so stop here
            chat.stop()
            break
        on_text(fix_sums(so_far.strip()))
    else:
        if should_stop():
            return None
    text = tidy("".join(got))
    backing = find_sources(text, read, embedder, question)
    if config.UNSUPPORTED == "drop":
        kept = [text[b.start : b.end] for b in backing if b.passage is not None or not b.checked]
        text = " ".join(kept)
        backing = find_sources(text, read, embedder, question)
    on_text(text)
    return Written(text, backing, read, time.perf_counter() - start, first, len(text.split()))
