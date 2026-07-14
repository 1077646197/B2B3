from __future__ import annotations

import ast
import math
import operator
import signal
from typing import Any


_BINARY_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_UNARY_OPERATORS = {ast.UAdd: operator.pos, ast.USub: operator.neg}

_CONSTANTS = {
    "pi": math.pi,
    "e": math.e,
    "tau": math.tau,
    "inf": math.inf,
}

_FUNCTIONS = {
    "sqrt": math.sqrt,
    "cbrt": lambda x: x ** (1 / 3) if x >= 0 else -((-x) ** (1 / 3)),
    "abs": abs,
    "ceil": math.ceil,
    "floor": math.floor,
    "round": round,
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "asin": math.asin,
    "acos": math.acos,
    "atan": math.atan,
    "atan2": math.atan2,
    "sinh": math.sinh,
    "cosh": math.cosh,
    "tanh": math.tanh,
    "exp": math.exp,
    "log": math.log,
    "log2": math.log2,
    "log10": math.log10,
    "log1p": math.log1p,
    "pow": operator.pow,
    "hypot": math.hypot,
    "degrees": math.degrees,
    "radians": math.radians,
    "factorial": math.factorial,
    "gcd": math.gcd,
    "max": max,
    "min": min,
    "sum": sum,
}

_MAX_EXPRESSION_LENGTH = 500
_MAX_EXPONENT = 1000
_MAX_RESULT = 1e300
_TIMEOUT_SECONDS = 5


class _TimeoutError(Exception):
    pass


def _timeout_handler(signum, frame):
    raise _TimeoutError("calculation timed out")


def _safe_number(value: Any) -> int | float:
    if isinstance(value, bool):
        raise ValueError("boolean values are not allowed")
    if isinstance(value, (int, float)):
        if isinstance(value, float) and not math.isfinite(value):
            raise ValueError("non-finite float encountered")
        return value
    raise ValueError(f"unsupported value type: {type(value).__name__}")


def _check_result(result: Any) -> int | float:
    if isinstance(result, complex):
        raise ValueError("complex results are not supported")
    if isinstance(result, float) and not math.isfinite(result):
        raise ValueError("non-finite result encountered")
    if abs(result) > _MAX_RESULT:
        raise ValueError("calculation result is out of range")
    return result


def _evaluate(node: ast.AST, steps: list[str] | None = None) -> int | float:
    if isinstance(node, ast.Expression):
        return _evaluate(node.body, steps)

    if isinstance(node, ast.Constant):
        return _safe_number(node.value)

    if isinstance(node, ast.Name):
        name = node.id
        if name in _CONSTANTS:
            if steps is not None:
                steps.append(f"{name} = {_CONSTANTS[name]}")
            return _CONSTANTS[name]
        raise ValueError(f"unknown variable: {name}")

    if isinstance(node, ast.UnaryOp):
        if type(node.op) not in _UNARY_OPERATORS:
            raise ValueError(f"unsupported unary operator: {type(node.op).__name__}")
        operand = _evaluate(node.operand, steps)
        result = _UNARY_OPERATORS[type(node.op)](operand)
        if steps is not None:
            op_symbol = "+" if isinstance(node.op, ast.UAdd) else "-"
            steps.append(f"{op_symbol}{operand} = {result}")
        return _check_result(result)

    if isinstance(node, ast.BinOp):
        if type(node.op) not in _BINARY_OPERATORS:
            raise ValueError(f"unsupported binary operator: {type(node.op).__name__}")
        left = _evaluate(node.left, steps)
        right = _evaluate(node.right, steps)
        if isinstance(node.op, ast.Pow):
            if abs(right) > _MAX_EXPONENT:
                raise ValueError(f"exponent magnitude must not exceed {_MAX_EXPONENT}")
            if abs(left) > 1e10 and right > 10:
                raise ValueError("base and exponent are too large")
        if isinstance(node.op, (ast.Div, ast.FloorDiv, ast.Mod)) and right == 0:
            raise ValueError("division by zero")
        result = _BINARY_OPERATORS[type(node.op)](left, right)
        if steps is not None:
            op_symbol_map = {
                ast.Add: "+",
                ast.Sub: "-",
                ast.Mult: "*",
                ast.Div: "/",
                ast.FloorDiv: "//",
                ast.Mod: "%",
                ast.Pow: "**",
            }
            symbol = op_symbol_map.get(type(node.op), "?")
            steps.append(f"{left} {symbol} {right} = {result}")
        return _check_result(result)

    if isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name):
            raise ValueError("only simple function calls are supported")
        func_name = node.func.id
        if func_name not in _FUNCTIONS:
            raise ValueError(f"unknown function: {func_name}")
        args = [_evaluate(arg, steps) for arg in node.args]
        if node.keywords:
            raise ValueError("keyword arguments are not supported")
        try:
            result = _FUNCTIONS[func_name](*args)
        except (ValueError, OverflowError, ZeroDivisionError) as exc:
            raise ValueError(f"function {func_name} failed: {exc}") from exc
        if steps is not None:
            args_str = ", ".join(str(a) for a in args)
            steps.append(f"{func_name}({args_str}) = {result}")
        return _check_result(result)

    if isinstance(node, ast.Tuple):
        return tuple(_evaluate(elt, steps) for elt in node.elts)

    if isinstance(node, ast.List):
        return [_evaluate(elt, steps) for elt in node.elts]

    raise ValueError(f"unsupported expression element: {type(node).__name__}")


def _analyze_expression(expression: str) -> dict:
    try:
        tree = ast.parse(expression, mode="eval")
    except SyntaxError as exc:
        raise ValueError("invalid arithmetic expression") from exc

    functions = set()
    constants = set()
    variables = set()
    operators = set()

    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            functions.add(node.func.id)
        elif isinstance(node, ast.Name) and not isinstance(node.ctx, ast.Store):
            name = node.id
            if name in _CONSTANTS:
                constants.add(name)
            elif name not in _FUNCTIONS:
                variables.add(name)
        elif isinstance(node, ast.BinOp):
            op_map = {
                ast.Add: "+",
                ast.Sub: "-",
                ast.Mult: "*",
                ast.Div: "/",
                ast.FloorDiv: "//",
                ast.Mod: "%",
                ast.Pow: "**",
            }
            if type(node.op) in op_map:
                operators.add(op_map[type(node.op)])
        elif isinstance(node, ast.UnaryOp):
            if isinstance(node.op, ast.USub):
                operators.add("-(unary)")
            elif isinstance(node.op, ast.UAdd):
                operators.add("+(unary)")

    return {
        "functions": sorted(functions),
        "constants": sorted(constants),
        "variables": sorted(variables),
        "operators": sorted(operators),
    }


def calculator(
    expression: str,
    show_steps: bool = False,
    analyze: bool = False,
    timeout: int = _TIMEOUT_SECONDS,
) -> dict:
    if not isinstance(expression, str) or not expression.strip():
        raise ValueError("expression must be a non-empty string")
    if len(expression) > _MAX_EXPRESSION_LENGTH:
        raise ValueError(f"expression is too long (max {_MAX_EXPRESSION_LENGTH} chars)")
    if not isinstance(timeout, int) or timeout <= 0:
        raise ValueError("timeout must be a positive integer")

    try:
        tree = ast.parse(expression, mode="eval")
    except SyntaxError as exc:
        raise ValueError("invalid arithmetic expression") from exc

    result_dict = {}

    if analyze:
        result_dict["analysis"] = _analyze_expression(expression)

    steps = [] if show_steps else None

    old_handler = None
    try:
        if timeout > 0:
            old_handler = signal.signal(signal.SIGALRM, _timeout_handler)
            signal.alarm(timeout)

        result = _evaluate(tree, steps)

        if old_handler is not None:
            signal.alarm(0)
            signal.signal(signal.SIGALRM, old_handler)
    except _TimeoutError:
        if old_handler is not None:
            signal.alarm(0)
            signal.signal(signal.SIGALRM, old_handler)
        raise TimeoutError(f"calculation timed out after {timeout}s")
    finally:
        if old_handler is not None:
            signal.alarm(0)

    result_dict["result"] = result

    if show_steps and steps:
        result_dict["steps"] = steps

    return result_dict


if __name__ == "__main__":
    import json
    import sys

    if len(sys.argv) < 2:
        print("Usage: python calculator.py '<expression>' [--steps] [--analyze]")
        sys.exit(1)

    expr = sys.argv[1]
    show_steps = "--steps" in sys.argv
    analyze = "--analyze" in sys.argv

    try:
        output = calculator(expr, show_steps=show_steps, analyze=analyze)
        print(json.dumps(output, indent=2, ensure_ascii=False))
    except Exception as exc:
        print(json.dumps({"error": str(exc)}, indent=2, ensure_ascii=False))
        sys.exit(1)