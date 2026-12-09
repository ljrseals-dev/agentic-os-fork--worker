# Local Model Candidates

**Status:** evidence review complete; model selection is **ON HOLD**  
**Review date:** 2026-12-07  
**Purpose:** compare local-capable model families against the hosted SubQ Savant 1.4 reference without authorizing downloads.

## Decision summary

No model is selected. No weights were downloaded, no runtime was installed, and no model was executed.

The submitted candidate sheet contains one model name that could not be verified against a first-party publisher source: **Qwen3.8 27B**. It is not an approved candidate until an official model card and exact upstream checkpoint are identified. Do not substitute a similarly named Qwen release.

The defensible shortlist from the sources reviewed is:

1. **Qwen3-14B / Qwen3-32B** — first local evaluation candidates; Apache-2.0; text models. Official model card reports 128K context for 14B/32B family members, but context support and memory fit must be measured on the target host.
2. **Llama 3.1 70B Instruct** — comparison candidate only; 128K context, but it is governed by the Llama 3.1 Community License, not Apache-2.0 or an OSI-approved open-source license. The license and use policy must be accepted separately.
3. **Mistral Large 4 (1T-A52B)** — upper-bound reference only; text+image and 1M context are claimed by the publisher. Its approximately 1T total parameters make it unsuitable as the default commodity local candidate. The Mistral Ecosystem Open-Weight License is modified MIT-style terms; Model-as-a-Service use requires a separate commercial license.
4. **SubQ Savant 1.4** — hosted baseline only, not a local candidate. Its weights are not publicly available in the reviewed official materials, and its API deployment sends data off-device.

## Evidence labels

- **OFFICIAL:** stated in a publisher's model card, official release note, or official technical documentation.
- **INDEPENDENT:** independently published evidence, not a publisher statement.
- **UNKNOWN:** not established by the sources reviewed.
- **NOT TESTED:** requires a target-host run or controlled experiment.
- **BLOCKED:** fails a non-negotiable project constraint.

A publisher's context-window claim is not a measured usable context result. A GGUF file's existence does not establish provenance, redistribution rights, runtime compatibility, or safe memory requirements.

## Candidate facts

| Candidate | Publisher | License status | Publisher context claim | Modality | Local status |
|---|---|---|---:|---|---|
| SubQ Savant 1.4 | Subquadratic | Proprietary hosted service; no public weights located | 4M tokens | Text; vendor integration material describes additional document/image input; verify exact API surface before use | **BLOCKED** for local-only |
| Qwen3-14B | Qwen / Alibaba | Apache-2.0 | 128K (publisher model card) | Text | **SHORTLIST** |
| Qwen3-32B | Qwen / Alibaba | Apache-2.0 | 128K (publisher release material) | Text | **SHORTLIST** |
| Llama 3.1 70B Instruct | Meta | Llama 3.1 Community License + Acceptable Use Policy | 128K | Text | **CONDITIONAL**; license gate |
| Mistral Large 4 (1T-A52B) | Mistral AI | Mistral Ecosystem Open-Weight License; separate MaaS grant required for model-as-a-service | 1M | Text + image | **REFERENCE ONLY**; host feasibility unknown and likely prohibitive |
| “Qwen3.8 27B” | Unverified | Unknown | Unverified | Unverified | **REJECT / HOLD** until exact official identity is proven |

### SubQ Savant 1.4

**OFFICIAL:** Subquadratic announced SubQ Savant 1.4 on 2026-12-02, with a 4M-token context claim and vendor-published benchmark and latency figures. Its release notes identify the model as a public-preview API model. The published pricing is $0.10 / million input tokens, $0.01 / million cached input tokens, and $0.50 / million output tokens.

**NOT TESTED:** the vendor benchmark results and latency figures have not been independently reproduced in this project.

**UNKNOWN:** the submitted sheet's asserted 3.872M input + 128K output split was not confirmed by the first-party sources reviewed here. Do not record it as consensus or a guaranteed request budget without a primary limit reference or reproducible API response.

**BLOCKED:** hosted API use violates the project's local-only / zero-telemetry requirement. Do not add a hosted fallback.

Sources:
- [Subquadratic: Introducing SubQ Savant](https://subq.ai/introducing-subq-savant)
- [Subquadratic API release notes](https://docs.subq.ai/using-the-api/release-notes/)

### Qwen3-14B and Qwen3-32B

**OFFICIAL:** Qwen's model materials identify Qwen3-14B as Apache-2.0 and list 14.8B parameters. Its model card states 32,768 native context and 131,072 tokens with YaRN. Qwen's release material lists Qwen3-32B with 128K context and Apache-2.0.

**NOT TESTED:** GGUF provenance, exact quant file sizes, runtime compatibility, prompt-template behavior, tool-call reliability, context retention, and hardware fit.

Sources:
- [Qwen3-14B model card](https://huggingface.co/Qwen/Qwen3-14B)
- [Qwen3 release announcement and model table](https://qwen.ai/blog?id=qwen3)

### Llama 3.1 70B Instruct

**OFFICIAL:** Meta lists 128K context for Llama 3.1 70B. The weights are governed by the Llama 3.1 Community License and its Acceptable Use Policy. This is not the same permission set as Apache-2.0.

**NOT TESTED:** local runtime, exact GGUF provenance, memory fit, and context behavior.

Source:
- [Meta Llama 3.1 70B Instruct model card and license](https://huggingface.co/meta-llama/Llama-3.1-70B-Instruct)

### Mistral Large 4 (1T-A52B)

**OFFICIAL:** the publisher model card reports a 1M context window, text+image input, approximately 1T total parameters and 52B active parameters (including embeddings/output layers, depending on the card's accounting). The model is under the Mistral Ecosystem Open-Weight License; a Model-as-a-Service business requires a separate commercial license.

**NOT TESTED:** a locally deployable quantization, minimum hardware, GGUF availability/provenance, and practical context length on the target host.

**REFERENCE ONLY:** active parameter count is not the same as resident weight memory. Do not estimate feasibility from active parameters alone; the full expert set, quantization, runtime, KV cache, and offload topology matter.

Sources:
- [Mistral Large 4 official model card](https://huggingface.co/mistralai/Mistral-Large-4-1T-A52B)
- [Mistral Large 4 quantization reference](https://huggingface.co/mistralai/Mistral-Large-4-1T-A52B-NVFP4)

## Hardware and quantization policy

No universal RAM/VRAM number is approved. For each exact model artifact, record:

- exact upstream repository, immutable revision, filename, quantization, byte size, SHA-256, and license files;
- runtime and version, backend, GPU model/count, VRAM, host RAM, OS/kernel, driver, and storage;
- measured peak resident RAM and VRAM, KV-cache allocation, prompt-evaluation throughput, generation throughput, and cold-start time;
- context tests at multiple lengths, including the longest length that passes the quality and memory gates;
- whether layers are GPU-resident, CPU-offloaded, or split across devices.

A rough lower bound for quantized weights is the actual file size. It is not a complete runtime budget. KV-cache memory depends on architecture, layers, KV-head count, head dimension, cache type, batch/concurrency, and context length. Use the runtime's measured allocation; do not promise a context length from the model card alone.

## Selection gate

Selection remains blocked until all of the following are recorded:

- [ ] Exact model identity and first-party model card.
- [ ] Full license text, use policy, redistribution obligations, and user acknowledgement.
- [ ] Exact checkpoint source and revision; no anonymous mirrors.
- [ ] GGUF provenance and integrity hashes, or a reproducible conversion procedure.
- [ ] Target hardware inventory; unknown values remain explicitly unknown.
- [ ] Runtime compatibility and memory/KV feasibility.
- [ ] Local-only network policy and a test proving no external fallback.
- [ ] Workload-specific evaluation plan for coding, reasoning, chat, and document ingestion.
- [ ] Explicit user authorization for the selected model and subsequent download.

**Current decision: HOLD.** This document does not authorize model selection, download, installation, API use, or runtime activation.
