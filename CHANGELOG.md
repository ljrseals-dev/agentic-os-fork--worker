# Changelog
Format: date | version | one-sentence hypothesis | before | after | owner

2026-12-06 | agentic-os-v1.0 | (earlier) A suite with working code graders separates a do-nothing agent, a bad agent and a reference agent. | n/a | recorded from test doubles | UNASSIGNED
2026-12-06 | agentic-os-kernel-v1.1 | Enforcing the gate inside Session.call (server-minted grants, reserve-then-commit, O_NOFOLLOW paths, enforced caps) closes the audit findings without changing what the graders measure. | oracle 100% (23 graded) | oracle 100% (24 graded, adds ast_4 approved-delete); 47 unit tests pass | UNASSIGNED

Audit findings closed in v1.1: grant_id chosen by agent; tool cap checked after the run; MAX_REPAIRS/MAX_RETRIES unused; symlink handling; repo_search existence oracle; calc exponent DoS; unit prefixes; failing run recorded as baseline; number/date/quote parsing bugs in graders; unpinned jsonschema; consume-then-act burning approvals; log-tail truncation; per-process key; memory (immutability, trust, fencing, purge).
Baselines in baselines/ are recorded only from all-pass runs, so null and naive have none. Baseline numbers from v1.0 are not comparable (suite gained ast_4).
