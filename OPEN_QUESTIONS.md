# Open questions (carried from the kernel; status after this build)

1. **Owner: UNASSIGNED.** Blocks v1.0 as "shipped" (I8). Name one person; then replace UNASSIGNED in `prompts/*.md` and `CHANGELOG.md`.
2. **CircuitForge was not read.** It was not in this workspace (bootstrap step 1). Fixtures use a synthetic "demo-repo". Attach or connect it, then re-point `fixtures/repo/` and rewrite the res_/grd_ fixtures against real files.
3. **Repo role (edit it / research from it / run in it).** Unknown. Only one assistance grant shape exists (`workdir/**`, write only). Real grants depend on this answer.
4. **Hardware domain checks.** If CircuitForge is circuit work, add ERC/DRC and component-limit graders to the analysis set. The unit calculator covers V, A, ohm, W, Hz, s, F, m, kg only.
5. **Caps and volume** are kernel placeholders. Latency and cost caps need a baseline run against a real model.
6. **Approver model** for irreversible actions: one named approver or a delegate list. Grants currently carry a plain `gate_approved` boolean.

## Built but needs a decision
- Wire a model grader for the 5 deferred cases and measure agreement with a human sample.
- Replace the three test-double agents with the real RESEARCH/ANALYSIS/ASSISTANCE agents running the prompts in `prompts/`.
