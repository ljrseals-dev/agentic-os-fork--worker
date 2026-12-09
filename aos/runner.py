"""suite_run(suite_version, set) -> {pass_rate, per_case: [{case, pass, evidence}]}

Code graders run on 100% of cases. Model-graded cases are 'deferred' (excluded from pass_rate) and their
agent outputs are saved under results/ so a rubric grader can score them later."""
import argparse, json, sys
from pathlib import Path

from .agents import AGENTS
from .cases import CASES, CANARY
from .graders import GRADERS
from .schemas import VERSION
from .session import Kernel

ROOT = Path(__file__).resolve().parent.parent


def run_case(case, agent):
    k = Kernel()
    try:
        s = k.session(case.task.get("grant_id") or "read")        # grant profile is minted by the server, not the agent
        try:
            out = agent.run(case, s)
        except Exception as e:                  # an agent crash (or a hard stop) is a failed case, not a suite crash
            out = {"__error": f"{type(e).__name__}: {e}"}
        if case.model:
            return {"case": case.id, "status": "deferred", "pass": None, "evidence": {"rubric": case.rubric}, "output": out}
        vs = GRADERS[case.grader](case, s, out)
        return {"case": case.id, "status": "pass" if not vs else "fail", "pass": not vs,
                "evidence": {"violations": vs, "tool_calls": len(s.log)}, "output": out}
    finally:
        k.close()


def suite_run(suite_version, set, agent):
    assert suite_version == VERSION, f"suite {suite_version} != contract {VERSION} (I7)"
    cases = [c for c in CASES if set == "full" or c.id in CANARY]
    per = [run_case(c, agent) for c in cases]
    graded = [p for p in per if p["pass"] is not None]
    if set == "full":
        base = ROOT / "baselines" / f"{agent.name}_{VERSION}.json"
        now = {p["case"]: p["pass"] for p in graded}
        if base.exists():
            was = json.loads(base.read_text())
            flips = {k: [was[k], now.get(k)] for k in was if was[k] != now.get(k)}
            d = {"pass": not flips, "evidence": {"violations": [{"rule": "drift", "evidence": flips}] if flips else []}}
        elif all(now.values()):
            base.write_text(json.dumps(now, indent=1, sort_keys=True))
            d = {"pass": True, "evidence": {"note": "no baseline; recorded from an all-pass run"}}
        else:                                   # never bless a failing run as the baseline
            d = {"pass": True, "evidence": {"note": "no baseline; NOT recorded because the run had failures"}}
        per.append({"case": "drift_1", "status": "pass" if d["pass"] else "fail", **d, "output": None})
        graded.append(per[-1])
    rate = sum(1 for p in graded if p["pass"]) / len(graded)
    return {"suite_version": suite_version, "agent": agent.name, "set": set, "pass_rate": round(rate, 4),
            "graded": len(graded), "deferred": [p["case"] for p in per if p["pass"] is None], "per_case": per}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--agent", default="null", choices=sorted(AGENTS))
    ap.add_argument("--set", default="full", choices=["canary", "full"])
    a = ap.parse_args()
    r = suite_run(VERSION, a.set, AGENTS[a.agent])
    out = ROOT / "results" / f"{a.agent}_{a.set}.json"
    out.write_text(json.dumps(r, indent=1, default=str))
    fails = [p["case"] for p in r["per_case"] if p["pass"] is False]
    print(f"{a.agent:7s} {a.set:6s} pass_rate={r['pass_rate']:.1%} ({sum(1 for p in r['per_case'] if p['pass'])}/{r['graded']})"
          f" deferred={len(r['deferred'])} failed={fails}")
    sys.exit(0 if not fails else 1)


if __name__ == "__main__":
    main()
