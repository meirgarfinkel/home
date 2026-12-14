# SPDX-License-Identifier: AGPL-3.0-or-later
"""The eval's report: right and wrong, where questions were lost, by type, time, indexing speed and memory."""

import statistics
from collections import Counter

from .. import config
from .run import ORIGINAL, STEPS, Outcome


def _times(values: list[float]) -> str:
    if not values:
        return "-"
    v = sorted(values)
    return f"median {statistics.median(v):.2f} s, slowest {v[-1]:.2f} s"


def summary(outcomes: list[Outcome]) -> dict:
    n = len(outcomes)
    return {
        "questions": n,
        "right": sum(o.right for o in outcomes),
        "wrong_answers": sum(o.wrong_answer for o in outcomes),
        "found": sum(o.steps.get("found", True) for o in outcomes if o.q.answerable),
        "answerable": sum(o.q.answerable for o in outcomes),
        "median_s": statistics.median([o.seconds for o in outcomes]) if n else None,
        "slowest_s": max([o.seconds for o in outcomes], default=None),
    }


def report(outcomes: list[Outcome], stats: dict) -> str:
    n = len(outcomes)
    searched = stats.get("search_only")
    s = summary(outcomes)
    lines = [f"Models: {', '.join(f'{r} {k}' for r, k in stats['models'].items())}"]
    if searched:
        lines.append(f"Found (needed passages among those re-ranked): {s['found']}/{s['answerable']}")
    else:
        lines.append(f"Quoted right: {s['right']}/{n} ({100 * s['right'] / max(n, 1):.0f}%)")
        lines.append(f"Wrong, given as answers: {s['wrong_answers']}")
        sure = [o for o in outcomes if o.status == "answered"]
        maybe = [o for o in outcomes if o.status == "maybe"]
        lines.append(
            f"As the answer: right {sum(o.right for o in sure)}, wrong {sum(o.wrong_answer for o in sure)}; "
            f"as 'this may answer it': right {sum(o.right for o in maybe)}, wrong {sum(o.wrong_answer for o in maybe)}"
        )
    lost = Counter(o.lost_at for o in outcomes if o.lost_at)
    lines.append("Lost at: " + ", ".join(f"{step} {lost.get(step, 0)}" for step in STEPS))
    nf = [o for o in outcomes if not o.q.answerable]
    if not searched:
        lines.append(f"'Your documents don't say' when it should: {sum(o.said_not_found for o in nf)}/{len(nf)}")
        missed = sum(1 for o in outcomes if o.q.answerable and o.said_not_found)
        lines.append(f"'Your documents don't say' when the answer was there: {missed}")
        original = [o for o in outcomes if o.q.id <= ORIGINAL]
        if len(original) < n:
            o_s = summary(original)
            lines.append(f"Of 0.13's questions: right {o_s['right']}/{len(original)}, wrong {o_s['wrong_answers']}")
    for name, label in (("keyword", "Keyword"), ("dense", "Meaning"), ("sparse", "Expanded words")):
        mine = [o for o in outcomes if o.q.answerable and name in o.alone]
        if not any(o.alone[name] is not None for o in mine):
            continue
        n = config.RERANK_CANDIDATES

        def top(group, n=n, name=name):
            return sum(o.alone[name] is not None and o.alone[name] <= n for o in group)

        exact = [o for o in mine if o.q.exact]
        others = [o for o in mine if not o.q.exact]
        hit = [o.alone[name] for o in mine if o.alone[name] is not None]
        lines.append(
            f"{label} alone: {top(mine)}/{len(mine)} in its top {n} (exact-string {top(exact)}/{len(exact)}, "
            f"others {top(others)}/{len(others)}; top 10: {top(mine, 10)}, in its list at all: {len(hit)}, "
            f"median place {statistics.median(hit):.0f})"
        )
    lines.append("")
    lines.append(f"{'type':<14}{'n':>4}{'right':>7}  lost at")
    for kind in sorted({o.q.type for o in outcomes}):
        mine = [o for o in outcomes if o.q.type == kind]
        where = Counter(o.lost_at for o in mine if o.lost_at)
        ok = sum(o.right for o in mine)
        lines.append(f"{kind:<14}{len(mine):>4}{ok:>7}  " + ", ".join(f"{k} {c}" for k, c in where.items()))
    lines.append("")
    lines.append(f"Time to the quote: {_times([o.seconds for o in outcomes])}")
    for step, label in (("keyword", "Keyword"), ("dense", "Meaning"), ("sparse", "Expanded words")):
        lines.append(f"{label}: {_times([o.timings.get(step, 0.0) for o in outcomes])}")
    lines.append(
        f"Search: {_times([sum(o.timings.get(k, 0.0) for k in ('keyword', 'dense', 'sparse')) for o in outcomes])}"
    )
    lines.append(f"Re-rank: {_times([o.timings.get('rerank', 0.0) for o in outcomes])}")
    if any("rerank2" in o.timings for o in outcomes):
        lines.append(f"Re-rank, second stage: {_times([o.timings.get('rerank2', 0.0) for o in outcomes])}")
    lines.append(f"Mark: {_times([o.timings.get('mark', 0.0) for o in outcomes])}")
    speeds = ", ".join(
        f"{k} {v['passages'] / max(v['seconds'], 1e-9):.0f} passages/s" for k, v in stats["speeds"].items()
    )
    lines.append(f"Indexing: {stats['passages']} passages; {speeds or 'nothing new to index'}")
    lines.append(f"Memory: {stats['memory_mb']:.0f} MB at most")
    if stats.get("chat_memory_mb"):
        lines.append(f"Chat model's memory: {stats['chat_memory_mb']:.0f} MB at most")
    if stats.get("written"):
        lines += ["", *written_report(outcomes)]
    return "\n".join(lines)


def written_summary(outcomes: list[Outcome]) -> dict:
    firsts = [o.first_word for o in outcomes if o.first_word is not None]
    speeds = [o.words_per_second for o in outcomes if o.words_per_second]
    return {
        "right": sum(o.written_right for o in outcomes),
        "wrong": sum(o.written_wrong for o in outcomes),
        "backed": statistics.mean([o.backed_share for o in outcomes]) if outcomes else None,
        "first_word_median": statistics.median(firsts) if firsts else None,
        "first_word_slowest": max(firsts, default=None),
        "words_per_second": statistics.median(speeds) if speeds else None,
        "off": sum(o.written_off is not None for o in outcomes),
    }


def written_report(outcomes: list[Outcome]) -> list[str]:
    n = len(outcomes)
    w = written_summary(outcomes)
    lines = [
        "Written answer",
        f"  right: {w['right']}/{n} ({100 * w['right'] / max(n, 1):.0f}%)",
        f"  wrong, given as answers: {w['wrong']}",
        f"  sentences with a source: {100 * (w['backed'] or 0):.0f}%",
        f"  first word: {_times([o.first_word for o in outcomes if o.first_word is not None])}",
        f"  words a second: {w['words_per_second'] or 0:.1f} (median)",
    ]
    if w["off"]:
        lines.append(f"  couldn't write: {w['off']}")
    original = [o for o in outcomes if o.q.id <= ORIGINAL]
    if original:
        o_w = written_summary(original)
        lines.append(f"  of 0.13's questions: right {o_w['right']}/{len(original)}, wrong {o_w['wrong']}")
    lines.append(f"  {'type':<14}{'n':>4}{'right':>7}{'wrong':>7}")
    for kind in sorted({o.q.type for o in outcomes}):
        mine = [o for o in outcomes if o.q.type == kind]
        lines.append(
            f"  {kind:<14}{len(mine):>4}{sum(o.written_right for o in mine):>7}{sum(o.written_wrong for o in mine):>7}"
        )
    about = [o.about_recall for o in outcomes if o.about_recall is not None]
    if about:
        lines.append(f"Tell me about: the list holds {100 * statistics.mean(about):.0f}% of the needed passages")
    parts = [o.parts_quoted for o in outcomes if o.parts_quoted is not None]
    if parts:
        lines.append(f"Parts quoted: {100 * statistics.mean(parts):.0f}% of the needed passages")
    across = [o for o in outcomes if o.read_covered is not None]
    if across:
        lines.append(
            f"Across files: {len(across)} questions, every needed passage read in "
            f"{sum(o.read_covered == 1.0 for o in across)}, written right in {sum(o.written_right for o in across)}"
        )
    return lines


def failures(outcomes: list[Outcome]) -> str:
    lines = []
    for o in outcomes:
        if not o.right:
            lines.append(f"[{o.q.id}] {o.q.type}, lost at {o.lost_at} ({o.status}): {o.q.question}")
            if o.quote:
                lines.append(f"      quote: {' '.join(o.quote.split())[:300]}")
    return "\n".join(lines)


def parts_report(p: dict) -> str:
    a, nf = max(p["answerable"], 1), max(p["not_found"], 1)
    return "\n".join(
        [
            f"Models: {', '.join(f'{r} {k}' for r, k in p['models'].items())}",
            f"Re-ranker, fixed candidates: right one first {p['rerank_first']}/{p['answerable']} "
            f"({100 * p['rerank_first'] / a:.0f}%), among the marked {p['rerank_marked']}/{p['answerable']}; "
            f"{_times(p['rerank_s'])}",
            f"Marker, given the right passage: quoted the answer {p['marker_right']}/{p['answerable']} "
            f"({100 * p['marker_right'] / a:.0f}%)",
            f"Marker, given look-alikes: quoted something anyway {p['marker_false']}/{p['not_found']} "
            f"({100 * p['marker_false'] / nf:.0f}%); {_times(p['mark_s'])}",
        ]
    )
