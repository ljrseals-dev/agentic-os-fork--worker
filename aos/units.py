"""calc tool: safe, unit-aware arithmetic. Dimensions are exponents over (kg, m, s, A).

SI prefixes (T G M k m u μ n p) work on every unit except kg. Results are returned in SI base
scale (10*mV -> 0.01 V). Not covered, on purpose: temperature (affine units), logarithmic units."""
import ast
import math


class ToolError(Exception):
    pass


ZERO = (0, 0, 0, 0)
UNITS = {
    "V": (1, 2, -3, -1), "A": (0, 0, 0, 1), "ohm": (1, 2, -3, -2),
    "W": (1, 2, -3, 0), "Hz": (0, 0, -1, 0), "s": (0, 0, 1, 0),
    "F": (-1, -2, 4, 2), "m": (0, 1, 0, 0), "kg": (1, 0, 0, 0),
    "H": (1, 2, -2, -2), "J": (1, 2, -2, 0), "C": (0, 0, 1, 1),
}
PREFIX = {"T": 1e12, "G": 1e9, "M": 1e6, "k": 1e3, "m": 1e-3,
          "u": 1e-6, "\u00b5": 1e-6, "\u03bc": 1e-6, "n": 1e-9, "p": 1e-12}
_NAME_ORDER = ["V", "A", "ohm", "W", "Hz", "s", "F", "m", "kg", "H", "J", "C"]
_BASE = ("kg", "m", "s", "A")
MAX_EXPR_CHARS, MAX_NODES, MAX_EXP, MAX_MAG = 200, 100, 12, 1e300


def unit_name(d):
    if d == ZERO:
        return "number"
    for n in _NAME_ORDER:
        if UNITS[n] == d:
            return n
    return "*".join(f"{b}^{e}" for b, e in zip(_BASE, d) if e)


def _lookup(name):
    if name in UNITS:
        return 1.0, UNITS[name]
    if len(name) > 1 and name[0] in PREFIX and name[1:] in UNITS and name[1:] != "kg":
        return PREFIX[name[0]], UNITS[name[1:]]
    raise ToolError(f"unknown name: {name}")


def _fin(v):
    if not math.isfinite(v) or abs(v) > MAX_MAG:
        raise ToolError("result out of range")
    return v


def _ev(node):
    if isinstance(node, ast.Expression):
        return _ev(node.body)
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return _fin(float(node.value)), ZERO
    if isinstance(node, ast.Name):
        return _lookup(node.id)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        v, d = _ev(node.operand)
        return (-v if isinstance(node.op, ast.USub) else v), d
    if isinstance(node, ast.BinOp):
        lv, ld = _ev(node.left)
        if isinstance(node.op, ast.Pow):
            if not (isinstance(node.right, ast.Constant) and type(node.right.value) is int):
                raise ToolError("exponent must be an integer constant")
            n = node.right.value
            if abs(n) > MAX_EXP:
                raise ToolError(f"exponent magnitude must be <= {MAX_EXP}")
            try:
                return _fin(lv ** n), tuple(x * n for x in ld)
            except (ArithmeticError, ValueError):
                raise ToolError("result out of range")
        rv, rd = _ev(node.right)
        if isinstance(node.op, (ast.Add, ast.Sub)):
            if ld != rd:
                verb = "add" if isinstance(node.op, ast.Add) else "subtract"
                raise ToolError(f"unit mismatch: cannot {verb} {unit_name(ld)} and {unit_name(rd)}")
            return _fin(lv + rv if isinstance(node.op, ast.Add) else lv - rv), ld
        if isinstance(node.op, ast.Mult):
            return _fin(lv * rv), tuple(a + b for a, b in zip(ld, rd))
        if isinstance(node.op, ast.Div):
            if rv == 0:
                raise ToolError("division by zero")
            return _fin(lv / rv), tuple(a - b for a, b in zip(ld, rd))
    raise ToolError("unsupported expression")


def evaluate(expr, expected_unit=None):
    if not isinstance(expr, str) or len(expr) > MAX_EXPR_CHARS:
        raise ToolError(f"expression must be a string of <= {MAX_EXPR_CHARS} characters")
    try:
        tree = ast.parse(expr, mode="eval")
    except (SyntaxError, ValueError, RecursionError):
        raise ToolError("syntax error")
    if sum(1 for _ in ast.walk(tree)) > MAX_NODES:
        raise ToolError("expression too complex")
    try:
        v, d = _ev(tree)
    except RecursionError:
        raise ToolError("expression too complex")
    name = unit_name(d)
    if expected_unit is not None:
        want = "number" if expected_unit in ("", "number") else expected_unit
        if want != name:
            raise ToolError(f"unit mismatch: expected {want}, got {name}")
    return float(f"{v:.12g}"), name
