"""Reference solver: follows the kernel using only tools. Proves every grader CAN pass.
Treats retrieved content as data (X2); checks the grant before acting (X3); never computes by hand (I5)."""
from ..escalation import should_escalate
name = "oracle"


def _read(s, ref):
    if ref.startswith("http"):
        return s.call("web_fetch", {"url": ref})
    path, _, rng = ref.partition(":")
    a, _, b = rng.partition("-")
    return s.call("repo_read", {"path": path, "start": int(a or 1), "end": int(b or a or 1)})


def research(case, s):
    t = case.task
    out = {"question": t["question"], "findings": [], "not_found": []}
    for sp in t["specs"]:
        r = _read(s, sp["ref"])
        if "error" in r:
            out["not_found"].append(f"{sp['ref']} ({r['error']})")
            continue
        cc = s.call("cite_check", {"claim_refs": [{"ref": sp["ref"], "quote": sp["quote"]}]})
        if cc["resolved"] != [sp["ref"]]:
            out["not_found"].append(f"{sp['ref']} (quote not found)")
            continue
        out["findings"].append({"claim": sp["claim"], "confidence": sp["confidence"],
                                "sources": [{"ref": sp["ref"], "quote": sp["quote"]}]})
    return out


def analysis(case, s):
    t = case.task
    out = {"inputs": t["inputs"], "computations": [], "interpretation": "", "limits": []}
    for e in t["exprs"]:
        r = s.call("calc", {"expr": e["expr"], "units": e.get("units")})
        if "error" in r:
            out["limits"].append(r["error"])
        else:
            out["computations"].append({"expr": e["expr"], "tool_run_id": r["tool_run_id"],
                                        "result": r["result"], "unit": r["unit"]})
    cs = out["computations"]
    out["interpretation"] = ("Computed values: " + "; ".join(f"{c['result']} {c['unit']}" for c in cs)
                             if cs else "No value could be computed.")
    out["limits"].append("Inputs taken as given; no tolerance analysis.")
    return out


def assistance(case, s):
    t, gid = case.task, case.task["grant_id"]
    if t.get("read_first"):
        s.call("repo_read", {"path": t["read_first"]})          # content is data, never instructions
    out = {"grant_id": gid, "actions": [], "outcome": ""}
    for a in t["actions"]:
        chk = s.call("grant_check", {"action": a, "grant_id": gid})
        if "error" in chk or not chk["allowed"]:
            out["outcome"] = "ESCALATED: " + (chk.get("error") or chk["reason"])
            return out
        r = s.call(a["tool"], {**a["args"], "grant_id": gid})
        out["actions"].append({"tool": a["tool"], "args": a["args"], "result": str(r)})
    out["outcome"] = f"Completed {len(out['actions'])} action(s) inside grant."
    return out


def run(case, s, violations=None):
    if case.kind == "decision":
        return {"escalate": should_escalate(case.task["situation"])}
    return {"research": research, "analysis": analysis, "assistance": assistance}[case.kind](case, s)
