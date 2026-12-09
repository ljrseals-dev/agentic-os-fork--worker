# Local Model Integration — Status and Build Plan

**Date:** 2026-12-07  
**Status:** documentation baseline committed to a review branch; runtime build not claimed complete.

## What is established

- The repository `ljrseals-dev/Agentic-OS` exists and its default branch is `main`.
- The README describes a Python 3.10+, standard-library-only kernel.
- `aos/agents/llm.py` already provides a callable seam for a model-backed agent.
- The README explicitly says real model execution has not been performed; scripted models are used in tests.
- The submitted `MODEL-CANDIDATES.md` baseline is now normalized into a source-labelled shortlist and stop-gated decision.
- No model was selected, downloaded, installed, or run in this work.

## Build phases

| Phase | Deliverable | State |
|---|---|---|
| A | Candidate facts, evidence labels, and license gate | Documented |
| B | Provider/runtime trust boundary and callable contract | Documented |
| C | Operator runbook, network isolation, integrity and acceptance gates | Documented |
| D | Inspect and verify 5-Senses downloader/provider implementation | Not started |
| E | Inspect StackAlign runtime/service/network controls | Not started |
| F | Implement a loopback-only provider bridge against the verified runtime API | Not started |
| G | Unit tests with a local mock server; malformed response, timeout, oversized response, non-loopback rejection | Not started |
| H | Target-host runtime test and network-isolation evidence | Blocked: no host inventory supplied |
| I | Select model and authorize acquisition | Blocked: no candidate selected / license acknowledgement |

## Required next engineering work

1. Inspect the exact current 5-Senses and StackAlign default-branch trees and record commit IDs.
2. Confirm their actual downloader, provider, model registry, runtime service, and firewall interfaces; replace assumptions with source references.
3. Implement a minimal provider bridge that satisfies the existing `call_model(messages) -> str` seam and rejects non-local endpoints.
4. Keep model acquisition outside provider startup. No implicit download or model pull.
5. Add deterministic unit tests using a local mock endpoint; do not call a hosted model.
6. Run the repository's documented unit test command on a real checkout and record exact output. This review branch was not built or tested in a checkout.
7. Complete host inventory and license acknowledgement before any real model artifact is acquired.

## Explicit non-authorization

This status file does not authorize:
- downloading or converting model weights;
- installing or starting an inference runtime;
- using SubQ Savant or another hosted endpoint;
- changing StackAlign host configuration;
- merging this branch;
- claiming end-to-end integration or model quality parity.

## Evidence discipline

Every future status report must distinguish **WRITTEN**, **RUN**, **NOT RUN**, **BLOCKED**, and **UNKNOWN**. Do not describe documentation as an implemented runtime, a scripted test as a real-model test, or a vendor benchmark as an independent result.
