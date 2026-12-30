"""Safe mathematical expression parser backed by SymPy with strict whitelist."""

from __future__ import annotations

import re
import sympy as sp
from sympy.parsing.sympy_parser import (
    convert_xor,
    implicit_multiplication_application,
    parse_expr,
    standard_transformations,
)

class UnsafeExpressionError(ValueError):
    """Raised when an expression contains disallowed syntax or symbols."""


_FORBIDDEN_PATTERNS = re.compile(
    r"(__|\bimport\b|\bexec\b|\beval\b|\bopen\b|\blambda\b|\bgetattr\b|\bsetattr\b|\[|\])"
)

_SAFE_FUNCTIONS: dict[str, object] = {
    "sqrt": sp.sqrt,
    "sin": sp.sin,
    "cos": sp.cos,
    "tan": sp.tan,
    "cot": sp.cot,
    "asin": sp.asin,
    "acos": sp.acos,
    "atan": sp.atan,
    "exp": sp.exp,
    "log": sp.log,
    "ln": sp.log,
    "abs": sp.Abs,
    "Abs": sp.Abs,
    "pi": sp.pi,
    "E": sp.E,
    "e": sp.E,
}

_TRANSFORMATIONS = standard_transformations + (
    implicit_multiplication_application,
    convert_xor,
)


def _find_matching_brace(s: str, open_idx: int) -> int:
    depth = 0
    for idx in range(open_idx, len(s)):
        ch = s[idx]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return idx
    return -1


def _replace_latex_command_1arg(s: str, cmd: str, fmt: str) -> str:
    pattern = re.compile(rf"\\{cmd}\s*\{{")
    while True:
        match = pattern.search(s)
        if not match:
            break
        open_idx = match.end() - 1
        close_idx = _find_matching_brace(s, open_idx)
        if close_idx == -1:
            break
        inner = s[open_idx + 1 : close_idx]
        replacement = fmt.format(inner)
        s = s[: match.start()] + replacement + s[close_idx + 1 :]
    return s


def _replace_latex_frac(s: str) -> str:
    pattern = re.compile(r"\\frac\s*\{")
    while True:
        match = pattern.search(s)
        if not match:
            break
        num_open = match.end() - 1
        num_close = _find_matching_brace(s, num_open)
        if num_close == -1:
            break
        rest_idx = num_close + 1
        while rest_idx < len(s) and s[rest_idx].isspace():
            rest_idx += 1
        if rest_idx >= len(s) or s[rest_idx] != "{":
            break
        den_close = _find_matching_brace(s, rest_idx)
        if den_close == -1:
            break
        num = s[num_open + 1 : num_close]
        den = s[rest_idx + 1 : den_close]
        s = s[: match.start()] + f"(({num})/({den}))" + s[den_close + 1 :]
    return s


def _normalize_latex_like(expr_str: str) -> str:
    s = expr_str.strip()
    # Convert Unicode superscripts first so √((x+1)²+1) becomes √((x+1)^2+1)
    s = s.replace("²", "^2").replace("³", "^3")
    s = s.replace("π", "pi")
    s = s.replace("−", "-")
    s = s.replace("·", "*").replace("×", "*")
    # Resolve \frac{...}{...} (supporting nested braces) before \sqrt{...}
    s = _replace_latex_frac(s)
    s = _replace_latex_command_1arg(s, "sqrt", " sqrt({})")
    # Handle √(...) with arbitrary nested parentheses before token/bare √
    s = re.sub(r"√\s*\(", " sqrt(", s)
    s = re.sub(r"√\s*([A-Za-z0-9_.]+)", r" sqrt(\1)", s)
    s = s.replace("√", " sqrt")
    s = s.replace("\\pi", "pi")
    s = s.replace("\\cdot", "*")
    s = s.replace("\\left", "").replace("\\right", "")
    # Convert remaining LaTeX grouping braces (e.g., x^{2}, e^{-x}) to parentheses
    s = s.replace("{", "(").replace("}", ")")
    return s.strip()


def parse_scalar_expr(
    raw: str | int | float,
    params: dict[str, float] | None = None,
) -> sp.Expr:
    """Safely parse a constant/parametric expression and substitute numeric params."""
    if isinstance(raw, (int, float)):
        return sp.Float(raw)
    expr_str = _normalize_latex_like(str(raw))
    if not expr_str:
        raise UnsafeExpressionError("Empty expression")
    if len(expr_str) > 200 or _FORBIDDEN_PATTERNS.search(expr_str):
        raise UnsafeExpressionError(f"Disallowed expression: {expr_str!r}")

    local_dict: dict[str, object] = dict(_SAFE_FUNCTIONS)
    sym_map: dict[sp.Symbol, sp.Expr] = {}
    if params:
        for k, v in params.items():
            if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", k):
                continue
            sym = sp.Symbol(k, real=True)
            local_dict[k] = sym
            sym_map[sym] = sp.Float(v)

    try:
        parsed = parse_expr(
            expr_str,
            local_dict=local_dict,
            transformations=_TRANSFORMATIONS,
            evaluate=True,
        )
    except Exception as exc:
        raise UnsafeExpressionError(f"Cannot parse expression '{expr_str}': {exc}") from exc

    if sym_map:
        parsed = parsed.subs(sym_map)
    # Ensure no free unknown symbols remain
    if parsed.free_symbols:
        unknown = ", ".join(sorted(str(s) for s in parsed.free_symbols))
        raise UnsafeExpressionError(f"Unknown symbols in expression '{expr_str}': {unknown}")
    return parsed


def parse_function_expr(
    raw: str | int | float,
    variable_name: str = "x",
    params: dict[str, float] | None = None,
) -> tuple[sp.Symbol, sp.Expr]:
    """Safely parse a univariate function f(x) for calculus operations."""
    x = sp.Symbol(variable_name, real=True)
    if isinstance(raw, (int, float)):
        return x, sp.Float(raw)

    expr_str = _normalize_latex_like(str(raw))
    if not expr_str:
        raise UnsafeExpressionError("Empty function expression")
    if len(expr_str) > 250 or _FORBIDDEN_PATTERNS.search(expr_str):
        raise UnsafeExpressionError(f"Disallowed function expression: {expr_str!r}")

    local_dict: dict[str, object] = dict(_SAFE_FUNCTIONS)
    local_dict[variable_name] = x
    sym_map: dict[sp.Symbol, sp.Expr] = {}
    if params:
        for k, v in params.items():
            if k == variable_name or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", k):
                continue
            sym = sp.Symbol(k, real=True)
            local_dict[k] = sym
            sym_map[sym] = sp.Float(v)

    try:
        parsed = parse_expr(
            expr_str,
            local_dict=local_dict,
            transformations=_TRANSFORMATIONS,
            evaluate=True,
        )
    except Exception as exc:
        raise UnsafeExpressionError(f"Cannot parse function '{expr_str}': {exc}") from exc

    if sym_map:
        parsed = parsed.subs(sym_map)

    extra = parsed.free_symbols - {x}
    if extra:
        unknown = ", ".join(sorted(str(s) for s in extra))
        raise UnsafeExpressionError(f"Unknown symbols in function '{expr_str}': {unknown}")
    return x, parsed
