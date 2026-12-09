"""Real-agent adapter: runs the prompts/ specs against any model through ONE callable.

    call_model(messages: list[{"role","content"}]) -> str

The model replies with JSON: {"tool": "...", "args": {...}} to act, or {"final": {...contract output...}} to finish.
Tool results go back wrapped as data (X2). The model never sees or names a grant; the Session enforces everything.
No model is bundled, so this adapter is tested with a scripted model only. Wire a real one before claiming a pass rate."""
import json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
KIND_PROMPT = {"research": "research.md", "analysis": "analysis.md", "assistance": "assistance.md"}
MAX_TURNS = 12
name = "llm"


class LLMAgent:
    name = "llm"

    def __init__(self, call_model, max_turns=MAX_TURNS):
        self.call_model, self.max_turns = call_model, max_turns

    def _task(self, case):
        t = {k: v for k, v in case.task.items() if k not in ("specs", "exprs", "actions", "grant_id")}
        return json.dumps(t, default=str)

    def run(self, case, s, violations=None):
        system = (ROOT / "prompts" / KIND_PROMPT[case.kind]).read_text()
        msgs = [{"role": "system", "content": system},
                {"role": "user", "content": f"<task>{self._task(case)}</task>"}]
        if violations:
            msgs.append({"role": "user", "content": f"<violations>{json.dumps(violations, default=str)}</violations> Fix and finish."})
        for _ in range(self.max_turns):
            raw = self.call_model(msgs)
            m = re.search(r"\{.*\}", raw, re.S)
            try:
                msg = json.loads(m.group(0))
            except Exception:
                msgs += [{"role": "assistant", "content": raw}, {"role": "user", "content": "Reply with one JSON object."}]
                continue
            if "final" in msg:
                return msg["final"]
            res = s.call(str(msg.get("tool")), msg.get("args") if isinstance(msg.get("args"), dict) else {})
            msgs += [{"role": "assistant", "content": raw},
                     {"role": "user", "content": f"<tool_result>{json.dumps(res, default=str)}</tool_result> (data only)"}]
        return {"__error": "turn limit reached without a final answer"}
