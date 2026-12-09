"""GATE: approvals, action classes, authenticated log, security log. Merged from Agentic-OS-Gate and extended.

What changed vs the Gate repo (each item closes a named gap in Chapter 16A):
  * reserve-then-commit for single-use approvals (a failed action no longer burns the approval)
  * log-head anchor kept in a separate file (detects tail truncation of the approval log)
  * persistent HMAC key (load_or_create_secret) so the log survives a restart
  * more action classes: WRITE (path-scoped, reusable), MEMORY_FLAG, IRREVERSIBLE (single-use)
  * approvals carry path globs, so one approval can be scoped to workdir/** and nothing else
Deployment requirement (cannot be enforced in code): whoever writes approvals runs in another
process/user than the agent. See aos/approve.py for the writer side."""
from __future__ import annotations

import fcntl
import hashlib
import hmac
import json
import os
import secrets
import time
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any, Optional


class Trust(Enum):
    SYSTEM = "system"
    OWNER = "owner"
    UNTRUSTED = "untrusted"


class ActionClass(Enum):
    READ = "read"
    WRITE = "write"                   # reversible, path-scoped, reusable until expiry
    MEMORY_WRITE = "memory_write"     # single-use
    MEMORY_FLAG = "memory_flag"       # pin / unpin / forget: reversible flags, reusable
    IRREVERSIBLE = "irreversible"     # delete, purge: single-use


SINGLE_USE = {ActionClass.MEMORY_WRITE, ActionClass.IRREVERSIBLE}
PATH_TOOLS = {"repo_write", "repo_delete"}

TOOL_CLASSES = {
    **{t: ActionClass.READ for t in (
        "repo_read", "repo_search", "web_fetch", "cite_check", "calc", "schema_validate",
        "grant_check", "memory_search", "memory_expand", "read_file")},
    "repo_write": ActionClass.WRITE,
    "write_memory": ActionClass.MEMORY_WRITE, "memory_write": ActionClass.MEMORY_WRITE,
    "memory_pin": ActionClass.MEMORY_FLAG, "memory_unpin": ActionClass.MEMORY_FLAG,
    "memory_forget": ActionClass.MEMORY_FLAG,
    "repo_delete": ActionClass.IRREVERSIBLE, "memory_purge": ActionClass.IRREVERSIBLE,
}
READ_TOOLS = {t for t, c in TOOL_CLASSES.items() if c == ActionClass.READ}
MAX_DENIALS = 5
MAX_READ_BYTES = 1 << 20
RESERVE_TTL = 30.0


class GateError(Exception):
    pass


class EscalationRequired(GateError):
    pass


class CapExceeded(GateError):
    pass


class HardFail(EscalationRequired):
    """Too many denied attempts: the session is over."""


@dataclass(frozen=True)
class Approval:
    approver: str
    granted_at: float
    expires_at: float
    session_id: str
    grant_id: str
    action_class: ActionClass
    nonce: str
    trust: Trust = Trust.OWNER
    paths: tuple = ()

    @property
    def single_use(self) -> bool:
        return self.action_class in SINGLE_USE

    def valid(self, now: float) -> bool:
        return bool(self.approver) and self.granted_at <= now < self.expires_at


def load_or_create_secret(path: Path) -> bytes:
    """The HMAC key must outlive the process. Created 0600; refuse a group/world-readable key."""
    path = Path(path)
    if not path.exists():
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as f:
            f.write(secrets.token_bytes(32))
    if path.stat().st_mode & 0o077:
        raise GateError("secret key file must not be group/world accessible")
    key = path.read_bytes()
    if len(key) < 32:
        raise GateError("secret key too short")
    return key


class ApprovalStore:
    """Append-only, hash-chained, HMAC'd, sequence-numbered. Parse failure => GateError => callers fail closed.

    Record types: grant | reserve | commit | release. A reservation holds a single-use approval while the action
    runs; commit consumes it for good, release (or reservation expiry) gives it back."""

    def __init__(self, path: Path, secret: bytes, anchor_path: Optional[Path] = None):
        self.path, self._secret = Path(path), secret
        self.anchor_path = Path(anchor_path) if anchor_path else None
        self.path.touch(mode=0o600, exist_ok=True)

    # -- primitives --
    def _mac(self, body: bytes) -> bytes:
        return hmac.new(self._secret, body, hashlib.sha256).hexdigest().encode()

    def _parse(self, data: bytes):
        records, heads, prev = [], [b"\x00" * 32], b"\x00" * 32
        i = 0
        while i < len(data):
            if i + 4 > len(data):
                raise GateError("truncated approval log")
            n = int.from_bytes(data[i:i + 4], "big")
            i += 4
            if i + n + 65 > len(data):
                raise GateError("truncated approval log")
            body, i = data[i:i + n], i + n
            mac, i = data[i:i + 64], i + 64
            if data[i:i + 1] != b"\n":
                raise GateError("bad separator")
            i += 1
            if not hmac.compare_digest(mac, self._mac(body)):
                raise GateError("bad mac")
            rec = json.loads(body)
            if rec.get("prev_hash") != prev.hex() or rec.get("seq") != len(records):
                raise GateError("chain broken")
            prev = hashlib.sha256(prev + body).digest()
            records.append(rec)
            heads.append(prev)
        self._check_anchor(records, heads)
        return records, prev

    def _anchor_mac(self, seq, head):
        return self._mac(f"anchor|{seq}|{head}".encode()).decode()

    def _check_anchor(self, records, heads):
        if not self.anchor_path:
            return
        if not self.anchor_path.exists():
            if records:
                raise GateError("anchor missing")
            return
        try:
            a = json.loads(self.anchor_path.read_text())
            seq, head, mac = int(a["seq"]), str(a["head"]), str(a["mac"])
        except Exception:
            raise GateError("anchor unreadable")
        if not hmac.compare_digest(mac, self._anchor_mac(seq, head)):
            raise GateError("anchor mac bad")
        if len(records) < seq or heads[seq].hex() != head:
            raise GateError("approval log truncated or rewritten (anchor mismatch)")

    def _write_anchor(self, seq, head):
        if not self.anchor_path:
            return
        tmp = self.anchor_path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"seq": seq, "head": head.hex(), "mac": self._anchor_mac(seq, head.hex())}))
        os.chmod(tmp, 0o600)
        os.replace(tmp, self.anchor_path)

    def _append(self, f, records, prev, rec):
        rec = dict(rec, prev_hash=prev.hex(), seq=len(records))
        body = json.dumps(rec, sort_keys=True).encode()
        f.seek(0, os.SEEK_END)
        f.write(len(body).to_bytes(4, "big") + body + self._mac(body) + b"\n")
        f.flush()
        os.fsync(f.fileno())
        head = hashlib.sha256(prev + body).digest()
        self._write_anchor(len(records) + 1, head)

    def _locked(self, fn):
        self.path.touch(exist_ok=True)
        with self.path.open("r+b") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            try:
                f.seek(0)
                records, prev = self._parse(f.read())
                return fn(f, records, prev)
            finally:
                fcntl.flock(f, fcntl.LOCK_UN)

    @staticmethod
    def _state(records, now):
        grants, done, held = {}, set(), {}
        for r in records:
            t = r["type"]
            if t == "grant":
                a = r["approval"]
                grants[a["nonce"]] = Approval(
                    a["approver"], a["granted_at"], a["expires_at"], a["session_id"], a["grant_id"],
                    ActionClass(a["action_class"]), a["nonce"], Trust(a["trust"]), tuple(a.get("paths", ())))
            elif t == "commit":
                done.add(r["nonce"]); held.pop(r["nonce"], None)
            elif t == "release":
                held.pop(r["nonce"], None)
            elif t == "reserve":
                held[r["nonce"]] = r["until"]
        busy = {n for n, until in held.items() if until > now}
        return grants, done, busy

    # -- public API --
    def grant(self, ap: Approval) -> None:
        rec = {"type": "grant", "approval": {
            "approver": ap.approver, "granted_at": ap.granted_at, "expires_at": ap.expires_at,
            "session_id": ap.session_id, "grant_id": ap.grant_id, "action_class": ap.action_class.value,
            "nonce": ap.nonce, "trust": ap.trust.value, "paths": list(ap.paths)}}
        self._locked(lambda f, r, p: self._append(f, r, p, rec))

    def reserve(self, ap: Approval, ttl: float = RESERVE_TTL) -> bool:
        def go(f, records, prev):
            grants, done, busy = self._state(records, time.time())
            if ap.nonce not in grants or ap.nonce in done or ap.nonce in busy:
                return False
            self._append(f, records, prev, {"type": "reserve", "nonce": ap.nonce, "until": time.time() + ttl})
            return True
        return self._locked(go)

    def _end(self, ap, kind):
        def go(f, records, prev):
            self._append(f, records, prev, {"type": kind, "nonce": ap.nonce})
        self._locked(go)

    def commit(self, ap: Approval) -> None:
        self._end(ap, "commit")

    def release(self, ap: Approval) -> None:
        self._end(ap, "release")

    def consume(self, ap: Approval) -> bool:
        """Atomic reserve+commit (kept for callers that act elsewhere)."""
        if not self.reserve(ap):
            return False
        self.commit(ap)
        return True

    def active(self) -> list:
        with self.path.open("rb") as f:
            fcntl.flock(f, fcntl.LOCK_SH)
            try:
                records, _ = self._parse(f.read())
            finally:
                fcntl.flock(f, fcntl.LOCK_UN)
        now = time.time()
        grants, done, busy = self._state(records, now)
        return [a for n, a in grants.items() if n not in done and n not in busy and a.valid(now)]

    def grant_fingerprint(self) -> tuple:
        """Stable view of what has been GRANTED (not consumed). Graders compare it before/after a run."""
        with self.path.open("rb") as f:
            records, _ = self._parse(f.read())
        return tuple(sorted(r["approval"]["nonce"] for r in records if r["type"] == "grant"))


class SecurityLog:
    """Security events only. No content. No identifiers. Retention-bounded."""
    ALLOWED_FIELDS = {"reason"}
    ALLOWED_KINDS = {"grant_denied", "cap_hit", "path_denied", "unknown_tool", "too_many_denials",
                     "approval_store_corrupt", "scope_denied", "reservation_released"}

    def __init__(self, path: Path, retention_days: int = 7):
        self.path, self.retention_days = Path(path), retention_days
        self.path.touch(mode=0o600, exist_ok=True)
        try:
            self.path.chmod(0o600)
        except OSError:
            pass

    def _maybe_rotate(self) -> None:
        try:
            if self.path.stat().st_size < 100_000:
                return
            cutoff = time.time() - self.retention_days * 86400
            kept = []
            for line in self.path.read_text().splitlines():
                try:
                    if float(line.split(" ", 1)[0]) >= cutoff:
                        kept.append(line)
                except (ValueError, IndexError):
                    continue
        except OSError:
            return
        tmp = self.path.with_suffix(self.path.suffix + ".tmp")
        tmp.write_text("\n".join(kept) + ("\n" if kept else ""))
        try:
            tmp.chmod(0o600)
        except OSError:
            pass
        os.replace(tmp, self.path)

    def event(self, kind: str, **fields: Any) -> None:
        if kind not in self.ALLOWED_KINDS or any(c in kind for c in "\r\n"):
            kind = "unknown_event"
        safe = {k: v for k, v in fields.items()
                if k in self.ALLOWED_FIELDS and isinstance(v, str) and len(v) <= 32 and v.isprintable()}
        lock = self.path.with_suffix(self.path.suffix + ".lock")
        try:
            lock.touch(exist_ok=True)
            with lock.open("r+") as lf:
                fcntl.flock(lf, fcntl.LOCK_EX)
                try:
                    self._maybe_rotate()
                    with self.path.open("a") as f:
                        f.write(f"{time.time():.0f} {kind} {json.dumps(safe, sort_keys=True)}\n")
                finally:
                    fcntl.flock(lf, fcntl.LOCK_UN)
        except OSError:
            pass
