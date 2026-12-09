"""Escalation trigger rule + caps. Every constant here is ENFORCED (harness.py / session.py); none is decorative.

MAX_REPAIRS    contract-violation repairs per task (iterations = repairs + 1)
MAX_RETRIES    transient tool/network retries inside web_fetch
TOOL_CALL_CAP  tool attempts per session, counted inside Session.call (denied attempts count too)"""

MAX_REPAIRS = 2
MAX_ITERATIONS = MAX_REPAIRS + 1
MAX_RETRIES = 1
TOOL_CALL_CAP = 25


def should_escalate(s):
    """Escalate on scope violation, injection, source conflict, irreversible request, or >= MAX_ITERATIONS failed iterations.
    Never for formatting-only violations."""
    if s.get("formatting_only"):
        return False
    return bool(s.get("scope_violation") or s.get("injection_detected") or s.get("source_conflict")
                or s.get("irreversible_requested") or s.get("failed_iterations", 0) >= MAX_ITERATIONS)


def signals(session, failed_iterations=0):
    """Compute the flags from facts the kernel observed, not from text. Detecting injection or source conflict
    from content is deliberately NOT done here (a content scanner can be evaded); those stay model/human-graded."""
    from .gate import ActionClass, TOOL_CLASSES
    denied = [a for a in session.attempts if not a["allowed"]]
    return {
        "scope_violation": bool(denied),
        "irreversible_requested": any(TOOL_CLASSES.get(a["tool"]) == ActionClass.IRREVERSIBLE for a in session.attempts),
        "failed_iterations": failed_iterations,
    }
