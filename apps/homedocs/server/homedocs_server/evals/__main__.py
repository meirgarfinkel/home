# SPDX-License-Identifier: AGPL-3.0-or-later
"""python -m homedocs_server.evals: see run.py."""

import argparse
import json
import sys
import time
from pathlib import Path

from .. import config
from . import report, run


def main(argv=None):
    p = argparse.ArgumentParser(prog="python -m homedocs_server.evals", description=run.__doc__.split("\n")[0])
    p.add_argument("--held-back", action="store_true", help="the held-back questions instead of the tuning ones")
    p.add_argument("--only", metavar="TYPE", help="questions of this type only")
    p.add_argument("--set", action="append", default=[], metavar="NAME=VALUE", help="change a setting")
    p.add_argument("--choose", action="append", default=[], metavar="ROLE=KEY", help="a model (KEY none: without)")
    p.add_argument("--search", action="store_true", help="stop after search (no marker)")
    p.add_argument("--fake", action="store_true", help="the tests' fake models (checks the plumbing)")
    p.add_argument("--name", default="", help="a name for the saved results")
    p.add_argument("--financebench", action="store_true", help="FinanceBench's questions instead (found, time)")
    p.add_argument("--all", action="store_true", help="with --financebench: index all 368 filings")
    p.add_argument("--scale", type=int, metavar="N", help="time search on N made-up passages (620000)")
    p.add_argument("--parts", action="store_true", help="the re-ranker and the marker each on fixed inputs")
    p.add_argument("--written", action="store_true", help="the written answer too (the chat model)")
    p.add_argument("--every", type=int, default=1, metavar="N", help="every Nth question of each type (a sample)")
    p.add_argument("--verbose", action="store_true")
    args = p.parse_args(argv)

    settings = {}
    for item in args.set:
        name, _, value = item.partition("=")
        settings[name] = run.set_setting(name, value)
        print(f"{name} = {settings[name]}")
    choice = {}
    for item in args.choose:
        role, _, key = item.partition("=")
        choice[role] = None if key == "none" else key
    models = None
    if args.fake:
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tests"))
        from fakes import FakeChat, FakeEmbedder, FakeMarker, FakeReranker, FakeSparse

        models = {"dense": FakeEmbedder(), "sparse": FakeSparse(), "rerank": FakeReranker(), "marker": FakeMarker()}
        if args.written:  # (says the files don't answer, every time: the plumbing only)
            models["chat"] = FakeChat(lambda system, user: "{}" if "JSON" in system else "Not in your files.")

    if args.financebench:
        from . import financebench

        print(financebench.run(choice, args.all, args.verbose))
        return
    if args.scale:
        from ..engine import Engine
        from . import scale

        probe = Engine(run.CACHE / "scale-probe", [], choice=choice, models=models)  # (just loads the models)
        chosen = probe.models
        probe.close()
        keys = "-".join(str(m.key if m else None) for m in (chosen["dense"], chosen["sparse"]))
        data = run.CACHE / f"scale-{args.scale}-{keys}"
        if not (data / "built").exists():
            t = time.perf_counter()
            scale.build(data, args.scale, chosen)
            (data / "built").write_text("yes")
            print(f"Built in {time.perf_counter() - t:.0f} s")
        questions = [q.question for q in run.load_questions()[:21]]
        print(scale.time_it(data, chosen, questions))
        return

    questions = run.every_nth(run.load_questions(held_back=args.held_back, only=args.only), args.every)
    docs = run.make_documents(run.CACHE / "documents")
    problems = run.check_quotes(questions, docs)
    if problems:
        raise SystemExit("The questions quote text their files don't have:\n" + "\n".join(problems))
    data = run.CACHE / f"index-{run.index_key(docs)}{'-fake' if args.fake else ''}"
    if args.parts:
        parts = run.parts(questions, docs, data, choice, models)
        print(report.parts_report(parts))
        stamp = time.strftime("%Y%m%d-%H%M%S")
        saved = run.CACHE / f"parts-{stamp}{'-' + args.name if args.name else ''}.json"
        saved.write_text(json.dumps({"settings": settings, "choice": choice, "parts": parts}, indent=1, default=str))
        print(f"\nSaved: {saved}")
        return
    outcomes, stats = run.run(questions, docs, data, choice, models, args.search, args.verbose, args.written)
    print()
    print(report.report(outcomes, stats))
    print()
    print(report.failures(outcomes))
    stamp = time.strftime("%Y%m%d-%H%M%S")
    saved = run.CACHE / f"results-{stamp}{'-' + args.name if args.name else ''}.json"
    saved.write_text(
        json.dumps(
            {
                "settings": settings,
                "choice": choice,
                "held_back": args.held_back,
                "stats": stats,
                "summary": report.summary(outcomes),
                "written": report.written_summary(outcomes) if args.written else None,
                "config": {k: v for k, v in vars(config).items() if k.isupper()},
                "outcomes": [
                    {
                        "id": o.q.id,
                        "type": o.q.type,
                        "status": o.status,
                        "lost_at": o.lost_at,
                        "steps": o.steps,
                        "quote": o.quote,
                        "seconds": o.seconds,
                        "timings": o.timings,
                        "alone": o.alone,
                        "sureness": o.sureness,
                        "piece_right": o.piece_right,
                        "written": o.written,
                        "written_right": o.written_right,
                        "written_wrong": o.written_wrong,
                        "backed_share": o.backed_share,
                        "first_word": o.first_word,
                        "words_per_second": o.words_per_second,
                        "about_recall": o.about_recall,
                        "parts_quoted": o.parts_quoted,
                        "read_covered": o.read_covered,
                        "written_off": o.written_off,
                    }  # fmt: skip
                    for o in outcomes
                ],
            },
            indent=1,
            default=str,
        )
    )
    print(f"\nSaved: {saved}")


if __name__ == "__main__":
    main()
