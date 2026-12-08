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
        from fakes import FakeEmbedder, FakeMarker, FakeReranker, FakeSparse

        models = {"dense": FakeEmbedder(), "sparse": FakeSparse(), "rerank": FakeReranker(), "marker": FakeMarker()}

    questions = run.load_questions(held_back=args.held_back, only=args.only)
    docs = run.make_documents(run.CACHE / "documents")
    problems = run.check_quotes(questions, docs)
    if problems:
        raise SystemExit("The questions quote text their files don't have:\n" + "\n".join(problems))
    data = run.CACHE / f"index-{run.index_key(docs)}{'-fake' if args.fake else ''}"
    outcomes, stats = run.run(questions, docs, data, choice, models, args.search, args.verbose)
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
