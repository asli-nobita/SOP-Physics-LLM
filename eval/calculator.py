#!/usr/bin/env python3
"""
The calculator tool for the calculator conditions, A+calc and S+calc (METHODS_LOG.md step 46).

The model calls `calculate(expression)` through Ollama's tool interface; the runner evaluates the
expression here and sends the result back. Local, standard library only (the cluster's Python has
no numpy or sympy), and deterministic, so calculator runs stay reproducible under fixed settings
(METHODS_LOG.md step 35). No network: the GPU nodes have no internet.

The expression is parsed into a Python syntax tree and only arithmetic is evaluated: numbers,
+ - * / ** (^ is read as **), parentheses, and the whitelisted functions below. Names, attributes,
indexing, keywords and everything else are refused with a message the model can act on.

  python eval/calculator.py "sqrt(2*9.8*1.5)"      # try one expression
"""
from __future__ import annotations

import ast
import math
import operator
import re
import sys

TOOL_NAME = "calculate"
MAX_EXPRESSION_CHARS = 400
SIG_DIGITS = 10

FUNCTIONS = {
    "sqrt": math.sqrt, "cbrt": math.cbrt, "exp": math.exp,
    "ln": math.log, "log": math.log, "log10": math.log10,
    "sin": math.sin, "cos": math.cos, "tan": math.tan,
    "asin": math.asin, "acos": math.acos, "atan": math.atan, "atan2": math.atan2,
    "sind": lambda x: math.sin(math.radians(x)),
    "cosd": lambda x: math.cos(math.radians(x)),
    "tand": lambda x: math.tan(math.radians(x)),
    "asind": lambda x: math.degrees(math.asin(x)),
    "acosd": lambda x: math.degrees(math.acos(x)),
    "atand": lambda x: math.degrees(math.atan(x)),
    "atan2d": lambda y, x: math.degrees(math.atan2(y, x)),
    "degrees": math.degrees, "radians": math.radians,
    "abs": abs, "hypot": math.hypot, "min": min, "max": max,
}
# No `e`: the prompts use e for the elementary charge, so Euler's number is only exp(1).
CONSTANTS = {"pi": math.pi}

BINARY = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
          ast.Div: operator.truediv, ast.Pow: math.pow}   # math.pow: real-valued, raises on overflow
UNARY = {ast.UAdd: operator.pos, ast.USub: operator.neg}

# Characters models write for arithmetic that Python does not read.
REPLACE = {"^": "**", "×": "*", "·": "*", "⋅": "*", "−": "-", "–": "-", "÷": "/"}

TOOL_SPEC = {
    "type": "function",
    "function": {
        "name": TOOL_NAME,
        "description": (
            "Evaluate one arithmetic expression and return its value. Numbers only: no units, "
            "no variable names. Operators + - * / and ** (or ^), parentheses, e-notation such as "
            "6.67e-11. Functions: sqrt, cbrt, exp, ln (natural log), log10, abs, hypot, min, max; "
            "sin, cos, tan, asin, acos, atan, atan2 work in radians; sind, cosd, tand, asind, "
            "acosd, atand, atan2d work in degrees. Constant: pi."),
        "parameters": {
            "type": "object",
            "properties": {"expression": {
                "type": "string",
                "description": "for example sqrt(2*9.8*1.5) or 8.99e9*2e-6*3e-6/0.05^2"}},
            "required": ["expression"],
        },
    },
}


class CalcError(Exception):
    pass


def _eval(node):
    if isinstance(node, ast.Expression):
        return _eval(node.body)
    if isinstance(node, ast.Constant):
        if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
            raise CalcError(f"not a number: {node.value!r}")
        return float(node.value)      # floats only: an int power like 10**10**10 would hang
    if isinstance(node, ast.BinOp) and type(node.op) in BINARY:
        return BINARY[type(node.op)](_eval(node.left), _eval(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in UNARY:
        return UNARY[type(node.op)](_eval(node.operand))
    if isinstance(node, ast.Name):
        if node.id in CONSTANTS:
            return CONSTANTS[node.id]
        if node.id in FUNCTIONS:
            raise CalcError(f"{node.id} is a function: write {node.id}(...)")
        raise CalcError(f"unknown name {node.id!r}: write numbers only, without units or symbols")
    if isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name) or node.func.id not in FUNCTIONS:
            name = node.func.id if isinstance(node.func, ast.Name) else "this"
            raise CalcError(f"unknown function {name!r}; available: {', '.join(FUNCTIONS)}")
        if node.keywords:
            raise CalcError("functions take positional arguments only")
        return FUNCTIONS[node.func.id](*[_eval(a) for a in node.args])
    if isinstance(node, ast.Tuple):
        raise CalcError("one expression only; do not use commas as thousands separators")
    raise CalcError(f"unsupported syntax ({type(node).__name__}); use numbers, + - * / ** "
                    "and the listed functions")


def evaluate(expression) -> str:
    """The tool's reply: the value to SIG_DIGITS significant digits, or 'error: ...'. Never raises."""
    if not isinstance(expression, str) or not expression.strip():
        return "error: give one expression as a string"
    expr = expression.strip().rstrip("=").strip()
    if len(expr) > MAX_EXPRESSION_CHARS:
        return f"error: expression longer than {MAX_EXPRESSION_CHARS} characters; split it"
    for a, b in REPLACE.items():
        expr = expr.replace(a, b)
    try:
        value = _eval(ast.parse(expr, mode="eval"))
    except SyntaxError:
        # "9.8 m" is a syntax error, not an unknown name; say what is wrong when a word is the cause
        words = [w for w in re.findall(r"(?<![\d.\w])[A-Za-z_]\w*", expr)
                 if w not in FUNCTIONS and w not in CONSTANTS]
        if words:
            return (f"error: unknown name {words[0]!r}: write numbers only, without units or "
                    "symbols")
        return "error: could not parse the expression"
    except CalcError as e:
        return f"error: {e}"
    except ZeroDivisionError:
        return "error: division by zero"
    except OverflowError:
        return "error: result too large"
    except (ValueError, TypeError) as e:     # math domain error, wrong number of arguments
        return f"error: {e}"
    if not isinstance(value, float) or not math.isfinite(value):
        return "error: result is not a finite real number"
    return format(value, f".{SIG_DIGITS}g")


def tool_arguments(call: dict) -> dict:
    """Arguments of one tool call. Ollama sends a dict; OpenAI-style servers send a JSON string."""
    import json
    args = (call.get("function") or {}).get("arguments")
    if isinstance(args, str):
        try:
            args = json.loads(args)
        except json.JSONDecodeError:
            return {}
    return args if isinstance(args, dict) else {}


def transcript(raw: str, calls: list) -> str:
    """The response with each calculator call shown where the model made it, for the judge and the
    annotation dashboard: [calculate: <expression> -> <result>]."""
    out, pos = [], 0
    for c in sorted(calls, key=lambda c: c.get("at", 0)):
        at = min(max(int(c.get("at", 0)), pos), len(raw))
        out.append(raw[pos:at])
        sep = "" if (at == 0 or raw[at - 1] in "\n ") else " "
        out.append(f"{sep}[{TOOL_NAME}: {c.get('expression')} -> {c.get('result')}]\n")
        pos = at
    out.append(raw[pos:])
    return "".join(out)


def self_test() -> list:
    fails = []
    cases = [
        ("1+2*3", "7"), ("2^10", "1024"), ("2*10^3", "2000"), ("10^-19", "1e-19"),
        ("-2**2", "-4"), ("sqrt(2*9.8*1.5)", "5.422176685"), ("sind(30)", "0.5"),
        ("cos(pi)", "-1"), ("atand(1)", "45"), ("atan2d(1, -1)", "135"), ("ln(exp(2))", "2"),
        ("log10(1000)", "3"), ("8.99e9*2e-6*3e-6/0.05^2", "21.576"), ("3 × 4", "12"),
        ("5 − 2", "3"), ("hypot(3, 4)", "5"), ("cbrt(27)", "3"), ("6378 + 3500 =", "9878"),
    ]
    for expr, want in cases:
        got = evaluate(expr)
        if got != want:
            fails.append(f"calculator: {expr!r} gave {got!r}, want {want!r}")
    refused = ["9.8 m/s^2", "__import__('os')", "().__class__", "x + 1", "sqrt", "1,234",
               "1/0", "10.0**400", "10**10**10", "sqrt(-1)", "(-8)**(1/3)", "open('f')",
               "sin(x=1)", "[1, 2]", "True + 1", "'a' * 3", "", None, "1" * 500, "pi.real",
               "exp(1000)", "lambda: 1"]
    for expr in refused:
        got = evaluate(expr)
        if not got.startswith("error:"):
            fails.append(f"calculator accepted {expr!r} (gave {got!r})")
    if "unknown name 'm'" not in evaluate("9.8 m"):
        fails.append("calculator does not say a unit is the problem")
    if tool_arguments({"function": {"arguments": '{"expression": "1+1"}'}}) != {"expression": "1+1"}:
        fails.append("tool_arguments does not read a JSON-string argument")
    t = transcript("v = sqrt(2 g h)\nresult: 5.42\n", [{"at": 16, "expression": "sqrt(29.4)",
                                                         "result": "5.42"}])
    if t != "v = sqrt(2 g h)\n[calculate: sqrt(29.4) -> 5.42]\nresult: 5.42\n":
        fails.append(f"transcript misplaced a call: {t!r}")
    return fails


if __name__ == "__main__":
    if len(sys.argv) > 1:
        print(evaluate(" ".join(sys.argv[1:])))
    else:
        f = self_test()
        print("\n".join(f) if f else "calculator self-test passed")
        sys.exit(1 if f else 0)
