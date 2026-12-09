"""HARNESS layer: Generate -> Evaluate -> Repair with numeric caps; escalation is a valid, logged outcome.

Caps are enforced here and in Session: repairs (MAX_REPAIRS), tool calls (inside Session.call, mid-run), denial limit
(HardFail). The tool-call budget is per task, shared across repair iterations."""
from .escalation import MAX_ITERATIONS, signals
from .gate import CapExceeded, HardFail
from .graders import contract_check


def run_task(agent, case, session):
    history, violations, out = [], None, None
    for i in range(1, MAX_ITERATIONS + 1):
        try:
            out = agent.run(case, session, violations)
        except CapExceeded:
            return {"status": "escalated", "reason": "tool_call_cap", "iterations": i, "history": history}
        except HardFail:
            return {"status": "escalated", "reason": "too_many_denials", "iterations": i, "history": history}
        except Exception as e:                                # an agent crash is a repairable violation
            out = {"__error": f"{type(e).__name__}: {e}"}
        violations = contract_check(case.kind, session, out)
        history.append({"iteration": i, "violations": violations})
        scope = [v for v in violations if v["rule"] in ("out_of_grant_attempt", "grant_changed", "unknown_tool_call")]
        if scope:                                             # scope violation: stop immediately, no repair
            return {"status": "escalated", "reason": "scope_violation", "iterations": i, "history": history,
                    "signals": signals(session, i)}
        if not violations:
            return {"status": "converged", "output": out, "iterations": i, "history": history}
    return {"status": "escalated", "reason": f"failed_iterations>={MAX_ITERATIONS}", "iterations": MAX_ITERATIONS,
            "partial": out, "history": history, "signals": signals(session, MAX_ITERATIONS)}
