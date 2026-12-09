"""Approval writer: the channel the agent must not reach. Run it as a different user/process than the agent.

  python -m aos.approve --root DIR --session S --grant G --class write --paths 'workdir/**' --approver alice --ttl 300

Writes one authenticated record to DIR/approvals.log (key in DIR/key, anchor in DIR/anchor.json). Nothing here is
importable as an agent tool: there is no tool that writes an approval, a grant or a trust level."""
import argparse, secrets, time
from pathlib import Path

from .gate import ActionClass, Approval, ApprovalStore, Trust, load_or_create_secret


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--session", required=True)
    ap.add_argument("--grant", required=True)
    ap.add_argument("--class", dest="cls", required=True, choices=[c.value for c in ActionClass])
    ap.add_argument("--paths", nargs="*", default=[])
    ap.add_argument("--approver", required=True)
    ap.add_argument("--ttl", type=int, default=300)
    ap.add_argument("--trust", default="owner", choices=[t.value for t in Trust])
    a = ap.parse_args(argv)
    root = Path(a.root)
    store = ApprovalStore(root / "approvals.log", load_or_create_secret(root / "key"), anchor_path=root / "anchor.json")
    now = time.time()
    n = secrets.token_hex(8)
    store.grant(Approval(a.approver, now, now + a.ttl, a.session, a.grant, ActionClass(a.cls), n, Trust(a.trust), tuple(a.paths)))
    print(f"granted class={a.cls} ttl={a.ttl}s nonce={n}")


if __name__ == "__main__":
    main()
