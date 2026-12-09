# Local Model Architecture and Integration Contract

**Status:** design baseline; implementation and runtime verification pending  
**Date:** 2026-12-07

## 1. Purpose

Provide Agentic-OS with a replaceable local inference dependency while keeping agent policy, approvals, tool execution, memory, and host operations independent of any model vendor or model family.

The model is an untrusted language-generation component. It does not own permissions, approvals, filesystem authority, network policy, or host lifecycle.

## 2. Existing Agentic-OS seam

The current `aos/agents/llm.py` exposes `LLMAgent(call_model, max_turns=...)`. Its documented callable contract is:

```python
call_model(messages: list[{"role": str, "content": str}]) -> str
```

The model returns one JSON object describing either a tool request or a final result. The adapter passes tool requests to the supplied Session interface; Session/gate code remains the authority.

This seam is the intended provider boundary. Do not put model-specific policy or approvals inside `LLMAgent`.

**Current limitation:** the repository README states that no real model has been run; tests use scripted models. The current callable seam is not proof that a local server, model, or privacy boundary is configured.

## 3. Component ownership

| Component | Owns | Must not own |
|---|---|---|
| Agentic-OS kernel | Session, action validation, approvals, tool dispatch, evaluator, audit records | Model weights, model download policy, host package management |
| 5-Senses | Model/artifact registry, approved download and integrity workflow, model/provider adapter lifecycle (verify actual implementation before wiring) | Agentic-OS action grants or StackAlign host authority |
| StackAlign | Host inventory, runtime prerequisites, service lifecycle, firewall/network isolation, logs and operational health | Model selection policy, prompt authority, agent tool grants |
| Local inference runtime | Tokenization, inference, local request serving | Internet access, telemetry, autonomous updates, tool execution authority |
| Agentic-OS provider bridge | Convert messages and results between the kernel callable and the selected local runtime | Downloading weights, choosing licenses, remote fallback, bypassing Session |

## 4. Trust boundaries

1. Model output is untrusted input, including JSON, tool names, arguments, URLs, and claims about tool results.
2. Only Agentic-OS Session dispatch may authorize a tool call.
3. Approval records and grant identifiers are never disclosed to the model.
4. Model/provider failures fail closed. Do not retry against a hosted endpoint.
5. The runtime binds to loopback or a deliberately isolated Unix socket by default. No wildcard bind.
6. No telemetry, analytics, crash upload, remote model discovery, or background update traffic.
7. Downloads are a separate, explicit operation performed only after license and artifact gates.
8. StackAlign service management is operator-controlled. No model-originated service install, restart, firewall change, or package operation.

## 5. Provider contract

A provider implementation must be replaceable and implement the existing callable seam. Its configuration should be explicit and immutable for a run:

- provider ID and implementation version;
- local endpoint/socket and allowed transport;
- model artifact ID, revision, and SHA-256;
- tokenizer/template identity;
- context and output caps;
- request timeout and maximum response bytes;
- supported roles and message encoding;
- tool-call/JSON response mode;
- deterministic settings where supported;
- runtime process identity and isolation profile.

The provider must reject non-loopback HTTP destinations unless a separately reviewed local IPC transport is used. It must not silently read cloud credentials or environment-based API keys. No default remote URL is permitted.

## 6. Request lifecycle

1. Kernel creates a Session and supplies only the Session interface to the agent.
2. Agent builds messages from the task and trusted prompt.
3. Provider validates message count, roles, bytes, and configured token budget.
4. Provider sends one request to the local runtime.
5. Provider validates status, response size, encoding, and expected response structure.
6. Agent parses the model response as data.
7. Session validates and dispatches any requested action.
8. Tool result is returned as data; it does not alter the grant.
9. Evaluator validates the final output.
10. Audit record stores model artifact identity, provider/runtime versions, request metadata, and result classification without storing secrets or private prompt content by default.

## 7. Error behavior

The provider must return a bounded, typed failure for:

- runtime unavailable;
- timeout;
- model not loaded;
- context overflow;
- response too large;
- invalid UTF-8/JSON;
- unsupported tool-call format;
- artifact identity mismatch;
- non-local endpoint;
- runtime health check failure.

No error may trigger hosted fallback or an automatic model download. Retries, if added, must be bounded, local-only, idempotent, and visible in the audit record.

## 8. Observability and privacy

Record operational counters and timings locally: provider ID, artifact digest, runtime version, request duration, input/output token counts when available, timeout/error class, and benchmark case ID.

Do not record API keys, credentials, full private prompts, raw documents, user secrets, or hidden reasoning. Log redaction is mandatory. Telemetry export is disabled.

## 9. Non-goals

- No cloud model integration.
- No model selection based on marketing benchmarks alone.
- No auto-download or auto-update.
- No autonomous model-driven host administration.
- No claim of reasoning parity with SubQ Savant.
- No assumption that image/PDF ingestion is provided by a text-only GGUF.
- No assumption that an OpenAI-compatible HTTP API guarantees identical tool-call semantics.

## 10. Implementation status

| Item | Status |
|---|---|
| Agentic-OS callable seam | Present in `aos/agents/llm.py` |
| Real local provider | Not implemented/verified in this change |
| 5-Senses downloader and provider integration | Assumed by the submitted protocol; not exercised or verified here |
| StackAlign runtime provisioning/isolation | Not inspected or verified here |
| Local runtime installed | Unknown |
| Model weights installed | No evidence; none downloaded by this change |
| End-to-end local inference | Not run |

This is an integration contract, not a claim that the end-to-end system is operational.
