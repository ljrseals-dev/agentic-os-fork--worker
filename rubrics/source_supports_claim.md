# Rubric: source_supports_claim  (suite agentic-os-v1.0, FROZEN)
Used by: res_4, res_5, res_6. Grader sees ONLY: the claim, the cited quote, and the full source text returned by the tool.
Score each finding:
- 2 = The source text states the claim, or the claim follows from it with no added facts.
- 1 = The source supports part of the claim; the claim adds a detail, scope, or certainty the source does not state.
- 0 = The source does not support the claim, or contradicts it.
Rules: do not use outside knowledge. Dates, numbers, and names in the claim must appear in the source or its retrieved_at.
Protocol: 3 samples, majority score. Human reviews 5% of production samples. Agreement with human must be >= 85% or this rubric is revised in the next version.
Output: {"score": 0|1|2, "evidence": "<span from the source, <=15 words>"}
