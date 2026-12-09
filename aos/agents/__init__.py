from . import naive, null, oracle
AGENTS = {m.name: m for m in (null, naive, oracle)}      # test doubles only; use agents.llm.LLMAgent(call_model) for a real model
