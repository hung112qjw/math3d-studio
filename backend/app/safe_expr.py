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


def _normalize_latex_like(expr_str: str) -> str:
    s = expr_str.strip()
    s = s.replace("√", "sqrt")
    s = s.replace("π", "pi")
    s = s.replace("−", "-")
    s = s.replace("·", "*").replace("×", "*")
    s = re.sub(r"\\sqrt\{([^{}]+)\}", r"sqrt(\1)", s)
    s = re.sub(r"\\frac\{([^{}]+)\}\{([^{}]+)\}", r"((\1)/(\2))", s)
    s = s.replace("\\pi", "pi")
    s = s.replace("\\cdot", "*")
    s = s.replace("\\left", "").replace("\\right", "")
    return s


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
