# Local Model Operations and Acceptance Gates

**Status:** operator runbook; execution blocked pending target-host inventory and model selection  
**Date:** 2026-12-07

## 1. Operating principles

- Local-only by default; no hosted fallback.
- No network access from the inference service unless a separately approved operation requires it. Model acquisition is not runtime inference.
- No background downloads, updates, telemetry, or model discovery.
- No installation until the exact model license and artifact source are approved.
- Unknown hardware and OS details stay unknown; do not infer them.
- Every benchmark result names the exact model digest, quantization, runtime, hardware, and test set.

## 2. Gate sequence

### Gate 0 — Repository and scope

- Confirm target repository and default branch.
- Confirm current source tree and existing provider/downloader contracts.
- Identify whether Agentic-OS, 5-Senses, and StackAlign repositories are reachable and inspectable.
- Record unresolved integration dependencies. Do not assume an adapter exists because a prompt says it does.

### Gate 1 — Model identity and license

- Verify the publisher's canonical model card and exact checkpoint repository.
- Read the complete license and acceptable-use policy, including redistribution, attribution, commercial use, and derivative-work terms.
- Record model revision and license-file hashes.
- Obtain explicit acknowledgement for any non-Apache or otherwise conditional license.
- Reject unknown or mismatched model names. No mirror is a substitute for an upstream source.

### Gate 2 — Host inventory and feasibility

Record before selecting a quantization:

- OS and release, kernel, CPU architecture, CPU model and core count;
- total/available RAM and swap;
- GPU model, count, driver, CUDA/ROCm/Metal version, and per-device VRAM;
- free disk space, filesystem, and target model storage path;
- inference runtime/version and supported model architecture;
- whether CPU-only operation is required or acceptable.

Estimate only after the inventory is complete. Then validate with measured peak RAM/VRAM and KV-cache use on the target host.

### Gate 3 — Artifact acquisition and integrity

Only after explicit approval:

1. Fetch from the exact approved upstream repository and revision.
2. Verify TLS and repository identity.
3. Verify publisher-provided hashes/signatures where available; otherwise calculate SHA-256 and record the trust limitation.
4. Store in a quarantine/staging directory, not the active model path.
5. Verify file size, format, metadata, tensor inventory, and quantization.
6. Verify license and accompanying notices are present.
7. Promote atomically only after all checks pass.
8. Never execute scripts, binaries, or model-supplied hooks from the artifact repository.

### Gate 4 — Runtime isolation

- Bind to loopback or a restricted Unix socket.
- Deny outbound network access for runtime process and service account.
- Disable telemetry, update checks, remote model discovery, and hosted fallback.
- Use a dedicated unprivileged service account.
- Make model directories read-only to the runtime where possible.
- Keep StackAlign host-management privileges outside the inference process.
- Verify isolation with firewall policy inspection and process-level network observation; a configuration flag alone is not proof.

### Gate 5 — Functional and quality acceptance

Run fixed, versioned datasets separately for:

- structured JSON and schema adherence;
- tool-call selection and argument correctness;
- coding tasks with executable tests;
- reasoning tasks with answer keys/rubrics;
- multi-turn chat and instruction adherence;
- document ingestion and retrieval;
- long-context retrieval at increasing input sizes;
- refusal, prompt injection, and untrusted tool-result handling.

Record sample count, prompts, expected outputs, scoring rubric, model digest, runtime, hardware, temperature/sampling settings, and raw aggregate results. Keep failures and abstentions in the denominator. Do not compare unlike benchmarks or report a single aggregate score without per-workload results.

### Gate 6 — Release

Release requires:

- all license, integrity, hardware, and privacy gates passed;
- no remote egress from inference runtime;
- all required functional tests passed;
- measured context and resource ceilings documented;
- rollback procedure tested;
- operator approval recorded.

## 3. Runtime network test

A valid network-isolation test must observe the actual inference process/service during startup, model load, inference, idle period, and shutdown. Verify that no external DNS lookup, TCP/UDP connection, or telemetry endpoint is contacted. Record tool, commands, timestamps, service PID/cgroup, firewall rules, and observed results.

Do not claim zero telemetry merely because a UI setting is disabled or a configuration file contains a telemetry flag.

## 4. Context and KV-cache measurement

Test progressively (for example 4K, 8K, 16K, 32K, 64K, then larger only when the previous step is safe). At each step record:

- actual token count, not character count;
- prompt-evaluation time and time to first token;
- generation throughput;
- peak host RAM and per-GPU VRAM;
- KV-cache allocation/type;
- output length and truncation;
- task accuracy/retrieval score.

The usable context is the largest tested size that satisfies memory, latency, and quality thresholds under the intended concurrency. It is not the advertised context window.

## 5. Rollback

- Stop inference service.
- Revert the active model pointer/configuration to the last verified artifact.
- Preserve failed artifact in quarantine with digest and reason.
- Restore the prior runtime configuration.
- Verify service health and network policy.
- Record rollback evidence; do not delete evidence or overwrite a verified artifact in place.

## 6. Acceptance record template

```text
Run ID:
Date/time:
Operator:
Repository commit:
Host OS/kernel/architecture:
CPU/RAM/swap:
GPU(s)/driver/VRAM:
Runtime/version:
Model upstream/revision:
Model file/quantization/size:
SHA-256:
License + acknowledgement:
Context tested / maximum passing:
Peak RAM / VRAM / KV cache:
Network-isolation evidence:
Workload dataset versions:
Per-workload scores:
Failures / abstentions:
Rollback test:
Decision: PASS | FAIL | BLOCKED
```

Until a completed acceptance record exists, deployment status is **NOT ACCEPTED**.
