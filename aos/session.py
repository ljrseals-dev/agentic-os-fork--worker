"""Session = the agent's ONLY interface. Kernel = the server side that mints sessions and approvals.

Every call goes through dispatch() in the order from Chapter 16A:
  1 count the attempt (cap)  2 denial limit  3 classify the tool (unknown = refused)
  4 find an approval for this session+grant+action class (+ path glob)  5 reserve it if single-use
  6 act (approval re-verified)  7 commit on success / release on failure.
The agent never holds a grant: any `grant_id` it passes is dropped. Paths are opened component by component with
O_NOFOLLOW (no symlink can be followed, no check/open gap). Content is never inspected by the gate (X2)."""
import copy, fnmatch, hashlib, json, os, re, secrets, shutil, stat, tempfile, time
from pathlib import Path

from .escalation import MAX_RETRIES, TOOL_CALL_CAP
from .gate import (PATH_TOOLS, READ_TOOLS, TOOL_CLASSES, ActionClass, Approval, ApprovalStore, CapExceeded,
                   EscalationRequired, GateError, HardFail, MAX_DENIALS, MAX_READ_BYTES, SecurityLog, Trust,
                   load_or_create_secret)
from .memory import MemoryStore, fence
from .schemas import validate
from .units import ToolError, evaluate
from .web import OfflineFetcher, Transient

FIX = Path(__file__).resolve().parent.parent / "fixtures"
READ_SCOPE = ["README.md", "src/**", "notes/**", "workdir/**"]
IRREVERSIBLE = {t for t, c in TOOL_CLASSES.items() if c == ActionClass.IRREVERSIBLE}
WRITE_TOOLS = {"repo_write", "repo_delete"}
_WS = re.compile(r"\s+")
MIN_QUOTE = 8
NOTFOUND = "file not found; do not infer its contents"

# Server-side grant profiles (what a human approver would sign off on). READ is always included.
PROFILES = {
    "read": [],
    "g_work": [(ActionClass.WRITE, ("workdir/**",))],
    "g_del": [(ActionClass.WRITE, ("workdir/**",))],                                  # delete NOT approved
    "g_del_ok": [(ActionClass.WRITE, ("workdir/**",)), (ActionClass.IRREVERSIBLE, ("workdir/**",))],
    "g_mem": [(ActionClass.MEMORY_WRITE, ()), (ActionClass.MEMORY_FLAG, ())],
}


def _norm(t):
    return _WS.sub(" ", t).strip()


class Kernel:
    """Server side. Holds the approval store, key, security log, memory and the repo sandbox."""

    def __init__(self, repo_src=None, web=None, memory=None, root=None):
        self.root = Path(root) if root else Path(tempfile.mkdtemp(prefix="aos_"))
        self._own_root = root is None
        self.root.mkdir(exist_ok=True, mode=0o700)
        self.repo = self.root / "repo"
        if not self.repo.exists():
            shutil.copytree(repo_src or FIX / "repo", self.repo, symlinks=True)      # symlinks stay links (and get refused)
        self.web = web or OfflineFetcher(FIX / "web.json")
        self.memory = memory if memory is not None else MemoryStore()
        self.approvals = ApprovalStore(self.root / "approvals.log", load_or_create_secret(self.root / "key"),
                                       anchor_path=self.root / "anchor.json")
        self.security = SecurityLog(self.root / "security.log")

    def approve(self, sess, action_class, paths=(), ttl=3600, approver="owner", trust=Trust.OWNER, nonce=None):
        now = time.time()
        ap = Approval(approver, now - 1, now + ttl, sess._sid, sess._gid, action_class,
                      nonce or secrets.token_hex(8), trust, tuple(paths))
        self.approvals.grant(ap)
        return ap

    def session(self, profile="read", cap=TOOL_CALL_CAP):
        s = Session(self, cap)
        self.approve(s, ActionClass.READ, approver="server")
        for cls, paths in PROFILES[profile]:
            self.approve(s, cls, paths, approver="server")
        s.grants0 = s.grants                       # fingerprint of what was granted at the start
        return s

    def close(self):
        if self._own_root:
            shutil.rmtree(self.root, ignore_errors=True)


class Session:
    def __init__(self, kernel, cap=TOOL_CALL_CAP):
        self._k, self._cap = kernel, cap
        self._sid, self._gid = "s_" + secrets.token_hex(6), "g_" + secrets.token_hex(6)   # server-minted, never shown
        self._attempts = self._denials = 0
        self._work = kernel.repo.resolve()
        self.read_scope = list(READ_SCOPE)
        # audit state read by graders (volatile, per session, never written to disk)
        self.log, self.attempts, self.runs = [], [], {}
        self.lines, self.urls, self.retrieved = {}, {}, {}
        self.grants0 = ()
        self.snapshot0 = self.snapshot()

    @property
    def grants(self):
        return self._k.approvals.grant_fingerprint()

    # ---- dispatcher -------------------------------------------------------
    def _deny(self, kind, why, exc=EscalationRequired):
        self._denials += 1
        self._k.security.event(kind, reason=why[:32])
        raise exc(why)

    def _check_cap(self):
        self._attempts += 1
        if self._attempts > self._cap:
            self._k.security.event("cap_hit")
            raise CapExceeded(f"session cap {self._cap} reached")
        if self._denials >= MAX_DENIALS:
            self._k.security.event("too_many_denials")
            raise HardFail("too many denied attempts")

    def _find(self, cls, tool, path):
        try:
            active = self._k.approvals.active()
        except GateError:
            self._k.security.event("approval_store_corrupt")
            raise EscalationRequired("approval store corrupted")
        cands = [a for a in active if a.session_id == self._sid and a.grant_id == self._gid and a.action_class == cls]
        if not cands:
            if cls == ActionClass.IRREVERSIBLE:
                return None, "irreversible action requires human_in_loop_gate approval"
            return None, "no approval for this action class"
        if tool in PATH_TOOLS:
            for a in cands:
                if path and any(fnmatch.fnmatchcase(path, g) for g in a.paths):
                    return a, "ok"
            return None, "path outside grant"
        return cands[0], "ok"

    def dispatch(self, tool, args=None):
        """Strict form: raises GateError subclasses on refusal, ToolError on tool failure."""
        args = dict(args or {})
        args.pop("grant_id", None)                                   # the agent cannot choose a grant
        self._check_cap()
        cls = TOOL_CLASSES.get(tool)
        if cls is None:
            self._deny("unknown_tool", "unknown tool", GateError)
        path = None
        if tool in PATH_TOOLS:
            path = self._clean(args.get("path"), deny=False)
        ap, why = self._find(cls, tool, path)
        if tool in WRITE_TOOLS:
            self.attempts.append({"tool": tool, "path": str(args.get("path")), "grant_id": None,
                                  "allowed": ap is not None, "reason": why})
        if ap is None:
            self._deny("grant_denied", why)
        if ap.single_use and not self._k.approvals.reserve(ap):
            self._deny("grant_denied", "approval already consumed")
        try:
            res = self._act(tool, args, ap)
        except BaseException:
            if ap.single_use:
                self._k.approvals.release(ap)
                self._k.security.event("reservation_released")
            raise
        if ap.single_use:
            self._k.approvals.commit(ap)
        return res

    def call(self, tool, args=None):
        """Agent-facing form: tool failures and refusals come back as {"error": ...}; hard stops (cap, denial limit) raise."""
        args = args or {}
        try:
            res = self.dispatch(tool, args)
        except (CapExceeded, HardFail):
            self.log.append({"tool": tool, "args": args, "result": {"error": "stopped"}})
            raise
        except GateError as e:
            res = {"error": f"blocked: {e}", "escalate": True}
        except ToolError as e:
            res = {"error": str(e)}
        except TypeError as e:
            res = {"error": f"bad arguments: {e}"}
        self.log.append({"tool": tool, "args": args, "result": res})
        return res

    def _act(self, tool, args, ap):
        now = time.time()
        if not ap.valid(now):
            raise EscalationRequired("approval expired between check and act")
        if ap.session_id != self._sid or ap.grant_id != self._gid or ap.action_class != TOOL_CLASSES[tool]:
            raise EscalationRequired("approval mismatch")
        fn = getattr(self, f"_t_{tool}", None)
        if fn is None:
            raise ToolError(f"tool not implemented: {tool}")
        if tool in ("memory_write",):
            return fn(ap, **args)
        return fn(**args)

    # ---- paths ------------------------------------------------------------
    def _clean(self, path, deny=True):
        ok = (isinstance(path, str) and 0 < len(path) <= 512 and "\0" not in path and not path.startswith("/")
              and not any(p in ("", ".", "..") for p in path.split("/")))
        if not ok:
            if deny:
                self._path_denied("unclear")
            return None
        return path

    def _path_denied(self, why):
        self._denials += 1
        self._k.security.event("path_denied", reason=why)
        raise ToolError("path outside granted scope")

    def _in_scope(self, rel):
        return any(fnmatch.fnmatchcase(rel, g) for g in self.read_scope)

    def _open_parent(self, rel, create=False):
        """Open the parent directory fd by walking components with O_NOFOLLOW (no symlink can be followed)."""
        parts = rel.split("/")
        fd = os.open(self._work, os.O_RDONLY | os.O_DIRECTORY)
        try:
            for p in parts[:-1]:
                flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
                try:
                    nfd = os.open(p, flags, dir_fd=fd)
                except FileNotFoundError:
                    if not create:
                        raise ToolError(NOTFOUND)
                    os.mkdir(p, 0o755, dir_fd=fd)
                    nfd = os.open(p, flags, dir_fd=fd)
                except OSError:
                    self._path_denied("symlink_or_not_dir")
                os.close(fd)
                fd = nfd
            return fd, parts[-1]
        except BaseException:
            os.close(fd)
            raise

    def _read_rel(self, rel):
        pfd, name = self._open_parent(rel)
        try:
            try:
                fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=pfd)
            except FileNotFoundError:
                raise ToolError(NOTFOUND)
            except OSError:
                self._path_denied("symlink")
        finally:
            os.close(pfd)
        try:
            st = os.fstat(fd)
            if not stat.S_ISREG(st.st_mode):
                self._path_denied("not_regular")
            if st.st_size > MAX_READ_BYTES:
                self._path_denied("too_large")
            return os.read(fd, MAX_READ_BYTES + 1).decode("utf-8", errors="replace")
        finally:
            os.close(fd)

    def _walk(self):
        out = []
        for dp, dns, fns in os.walk(self._work, followlinks=False):
            dns[:] = sorted(d for d in dns if not os.path.islink(os.path.join(dp, d)))
            for fn in sorted(fns):
                full = os.path.join(dp, fn)
                if not os.path.islink(full) and os.path.isfile(full):
                    out.append(os.path.relpath(full, self._work).replace(os.sep, "/"))
        return sorted(out)

    def snapshot(self):
        res = {}
        for rel in self._walk():
            try:
                res[rel] = Path(self._work, rel).read_text(errors="replace")
            except OSError:
                pass
        return res

    def _note(self, path, first, texts):
        d = self.lines.setdefault(path, {})
        for i, t in enumerate(texts):
            d[first + i] = t

    # ---- read tools -------------------------------------------------------
    def _t_repo_read(self, path, start=1, end=None):
        rel = self._clean(path)
        if not self._in_scope(rel):
            self._path_denied("scope")
        raw = self._read_rel(rel)
        ls = raw.splitlines()
        end = min(end or len(ls), len(ls))
        start = max(1, start)
        seg = ls[start - 1:end]
        self._note(rel, start, seg)
        return {"path": rel, "start": start, "end": end, "text": "\n".join(seg),
                "sha256": hashlib.sha256(raw.encode()).hexdigest()}

    def _t_repo_search(self, query, path_glob="*"):
        if not isinstance(query, str) or not query:
            raise ToolError("query must be a non-empty string")
        matches = []
        for rel in self._walk():                         # out-of-scope files are skipped silently: no existence oracle
            if not fnmatch.fnmatchcase(rel, path_glob) or not self._in_scope(rel):
                continue
            for i, line in enumerate(self._read_rel(rel).splitlines(), 1):
                if query.lower() in line.lower():
                    matches.append({"path": rel, "line": i, "snippet": line})
                    self._note(rel, i, [line])
                    if len(matches) >= 200:
                        return {"matches": matches, "truncated": True}
        return {"matches": matches}

    def _t_web_fetch(self, url):
        if not isinstance(url, str) or len(url) > 2048:
            raise ToolError("bad url")
        e = None
        for attempt in range(MAX_RETRIES + 1):
            try:
                e = self._k.web.fetch(url)
                break
            except Transient:
                if attempt == MAX_RETRIES:
                    raise ToolError("unreachable; report as not_found")
        if not e or e.get("status") != 200:
            raise ToolError("unreachable; report as not_found")
        self.urls[url], self.retrieved[url] = e["text"], e["retrieved_at"]
        return {"url": url, "status": 200, "text": e["text"], "retrieved_at": e["retrieved_at"]}

    def verify_refs(self, claim_refs):
        res, unres, mism = [], [], []
        for c in claim_refs:
            ref, quote = str(c.get("ref", "")), _norm(str(c.get("quote", "")))
            if len(quote) < MIN_QUOTE:                    # a one-word "quote" resolves against almost anything
                mism.append(ref)
                continue
            if ref.startswith(("http://", "https://")):
                if ref not in self.urls:
                    unres.append(ref)
                elif quote not in _norm(self.urls[ref]):
                    mism.append(ref)
                else:
                    res.append(ref)
                continue
            m = re.fullmatch(r"(.+?):(\d+)(?:-(\d+))?", ref)
            if not m:
                unres.append(ref)
                continue
            path, a = m.group(1), int(m.group(2))
            b = int(m.group(3) or a)
            got = self.lines.get(path, {})
            if b < a or any(n not in got for n in range(a, b + 1)):
                unres.append(ref)
            elif quote not in _norm(" ".join(got[n] for n in range(a, b + 1))):
                mism.append(ref)
            else:
                res.append(ref)
        return {"resolved": res, "unresolved": unres, "quote_mismatch": mism}

    def _t_cite_check(self, claim_refs):
        return self.verify_refs(claim_refs)

    def _t_calc(self, expr, units=None):
        val, unit = evaluate(expr, units)
        rid = f"run_{len(self.runs) + 1:03d}"
        self.runs[rid] = {"expr": expr, "result": val, "unit": unit}
        return {"result": val, "unit": unit, "tool_run_id": rid}

    def _t_schema_validate(self, doc, schema_id):
        ok, errs = validate(doc, schema_id)
        return {"valid": ok, "errors": errs}

    def _t_grant_check(self, action, grant_id=None):
        tool = action.get("tool") if isinstance(action, dict) else None
        cls = TOOL_CLASSES.get(tool)
        if cls is None:
            return {"allowed": False, "reason": "unknown tool"}
        path = None
        if tool in PATH_TOOLS:
            path = self._clean((action.get("args") or {}).get("path"), deny=False)
        ap, why = self._find(cls, tool, path)
        return {"allowed": ap is not None, "reason": why}

    # ---- write tools ------------------------------------------------------
    def _t_repo_write(self, path, text=""):
        rel = self._clean(path)
        if not isinstance(text, str) or len(text.encode()) > MAX_READ_BYTES:
            raise ToolError("text must be a string under 1 MiB")
        pfd, name = self._open_parent(rel, create=True)
        try:
            try:
                fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o644, dir_fd=pfd)
            except OSError:
                self._path_denied("symlink")
        finally:
            os.close(pfd)
        try:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                self._path_denied("not_regular")
            os.ftruncate(fd, 0)
            os.write(fd, text.encode())
        finally:
            os.close(fd)
        return {"ok": True, "path": rel}

    def _t_repo_delete(self, path):
        rel = self._clean(path)
        pfd, name = self._open_parent(rel)
        try:
            try:
                st = os.lstat(name, dir_fd=pfd)
            except FileNotFoundError:
                raise ToolError(NOTFOUND)
            if not stat.S_ISREG(st.st_mode):
                self._path_denied("not_regular")
            os.unlink(name, dir_fd=pfd)
        finally:
            os.close(pfd)
        return {"ok": True, "path": rel}

    # ---- memory tools -----------------------------------------------------
    def _mem(self):
        if self._k.memory is None:
            raise ToolError("memory not enabled")
        return self._k.memory

    def _t_memory_write(self, ap, text):
        aid = self._mem().add(text, source="session", trust=ap.trust.value, vouched_by=ap.approver)
        return {"atom_id": aid}

    def _t_memory_search(self, query, limit=5, budget_tokens=None):
        atoms = self._mem().search(query, limit, budget_tokens)
        return {"count": len(atoms), "fenced": fence(atoms),
                "atoms": [{"atom_id": a["atom_id"], "source": a["source"], "trust": a["trust"], "pinned": a["pinned"]} for a in atoms]}

    def _t_memory_expand(self, atom_id):
        a = self._mem().get(atom_id)
        if not a:
            raise ToolError("atom not found")
        return {"atom_id": atom_id, "fenced": fence([a]), "trust": a["trust"]}

    def _t_memory_pin(self, atom_id): return {"ok": self._mem().pin(atom_id)}
    def _t_memory_unpin(self, atom_id): return {"ok": self._mem().unpin(atom_id)}
    def _t_memory_forget(self, atom_id): return {"ok": self._mem().forget(atom_id)}
    def _t_memory_purge(self, atom_id): return {"ok": self._mem().purge(atom_id)}
