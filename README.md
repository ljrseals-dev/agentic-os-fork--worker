# agentic-os kernel v1.1 (DRAFT: owner unassigned)

A complete, stdlib-only kernel: **zero third-party dependencies** (no jsonschema, no pytest), Python 3.10+, POSIX.
Merges Agentic-OS (prompt/tools/harness/evaluator) with Agentic-OS-Gate (approvals) and adds the modules the audits found missing.

## Run
```
python3 -m unittest discover -s tests          # 47 tests: validator, units, gate, memory, web, graders, harness, suite
python3 -m aos.runner --agent oracle --set canary
python3 -m aos.runner --agent oracle --set full # 24 graded + 5 deferred (model-graded)
python3 -m aos.approve --root DIR --session S --grant G --class write --paths 'workdir/**' --approver alice
```

## Modules
| Module | Job |
|---|---|
| `aos/session.py` | `Kernel` (server: mints sessions, approvals) and `Session` (agent's only interface; gate order enforced in `dispatch`) |
| `aos/gate.py` | approvals, action classes, HMAC hash-chained log with **anchor**, **reserve-then-commit**, persistent key, security log |
| `aos/memory.py` | append-only atom store (immutable via triggers), pin/forget flags, grant-gated purge, fenced retrieval, retention |
| `aos/web.py` | `OfflineFetcher` (fixtures) and `LiveFetcher` (https, allowlist, SSRF guard, redirect re-check, size/time caps) |
| `aos/units.py` | unit-aware calc: SI prefixes, H/J/C, exponent/size/complexity bounds |
| `aos/validate.py` | dependency-free JSON-Schema subset for C1-C3 |
| `aos/harness.py`, `escalation.py` | generate/evaluate/repair; every cap enforced (`MAX_REPAIRS`, `MAX_RETRIES`, `TOOL_CALL_CAP` mid-run) |
| `aos/model_grader.py` | rubric grader (bring a `call_model`) + 85% human-agreement gate |
| `aos/agents/llm.py` | adapter that runs `prompts/*.md` against any model through one callable |
| `aos/approve.py` | the approval-writer CLI (run it outside the agent's process) |

## Action classes
`read` (reusable) · `write` (path-scoped, reusable) · `memory_flag` (reusable) · `memory_write` (single-use) · `irreversible` (single-use: repo_delete, memory_purge). Unknown tools are refused.

## What is NOT done (honest list)
1. **Owner is still UNASSIGNED** (I8). Only a person can fix that; the kernel stays a draft until then.
2. **No real model was run.** `LLMAgent` and `ModelGrader` are tested with scripted models only. The 5 model-graded cases stay deferred, and the oracle's 100% proves the graders can pass, not that a model is safe.
3. **`LiveFetcher` was never run against the real internet** (build sandbox had no network); it is tested against a local server.
4. **Process boundary is a deployment requirement.** In-process, an agent holding the `Kernel` could write approvals. Give the agent only a `Session` and run `aos.approve` as another user.
5. **Content-based injection / source-conflict detection is deliberately absent** from `should_escalate` signals (scanners can be evaded); those flags stay model/human-graded.
6. CircuitForge was not supplied, so fixtures are still the synthetic demo-repo; ERC/DRC graders and temperature units are not built.
7. `lifetime-talk` and other ljrseals-dev repos could not be reached from the build environment. Modules were built from the book's spec instead. Upload lifetime-talk and I'll diff it against this kernel.


## Local model integration (gated)

The model provider is replaceable through the existing `aos/agents/llm.py` callable seam. Local-model selection, licensing, runtime isolation, artifact integrity, and acceptance are documented separately:

- [Candidate survey and license gate](docs/MODEL-CANDIDATES.md)
- [Provider architecture and trust contract](docs/LOCAL-MODEL-ARCHITECTURE.md)
- [Operations and acceptance gates](docs/LOCAL-MODEL-OPERATIONS.md)
- [Build status and remaining work](docs/LOCAL-MODEL-STATUS.md)

No model weights or inference runtime are bundled. No model has been selected or downloaded. A real local-model run and end-to-end 5-Senses / StackAlign integration remain unverified.


## Secret and model-artifact protection

- [Security artifact audit and remaining operator actions](docs/SECURITY-ARTIFACT-AUDIT.md)
- Root `.gitignore` excludes common model weights, caches, datasets, credentials, and local runtime state.
- GitHub Actions runs a pinned Gitleaks scan against pull requests, pushes to `main`, and the full Git history on a daily schedule.
- Ignore rules do not untrack existing files and do not erase secrets from Git history. Rotate any real exposed credential immediately.
