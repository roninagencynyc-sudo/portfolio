"""Run three synthetic examples and print reproducible, input-free trace data."""
from dataclasses import asdict
import json
from router import AuthFailure, Budget, Route, Router


def fail(_):
    raise AuthFailure("synthetic denial")


def main():
    budget = Budget(run_cap=2, day_cap=2)
    r = Router({
        "builder": Route("family-a", 1, fail),
        "alternate": Route("family-b", 1, lambda _: "synthetic work product"),
        "reviewer": Route("family-a", 0, lambda _: "synthetic independent review"),
        "local": Route("family-c", 0, lambda _: "synthetic local output"),
    }, {"BUILD": ("builder", "alternate", "local"),
        "VERIFY": ("alternate", "reviewer"),
        "ROUTINE": ("builder", "alternate", "local")}, budget, now=lambda: 100)
    work = r.run("BUILD", "synthetic artifact")
    review = r.run("VERIFY", "synthetic artifact", produced_by=work.route)
    routine = r.run("ROUTINE", "synthetic task")
    for result in (work, review, routine):
        print(json.dumps({"task": result.task, "route": result.route,
            "status": result.status, "attempts": [asdict(a) for a in result.attempts]}, sort_keys=True))
    print(json.dumps({"budget": asdict(budget)}, sort_keys=True))


if __name__ == "__main__":
    main()
