"""A safe arithmetic evaluator: numbers, + - * / // % ** and parentheses, nothing else."""

import ast
from collections.abc import Callable

_BINARY: dict[type[ast.operator], Callable[[float, float], float]] = {
    ast.Add: lambda a, b: a + b,
    ast.Sub: lambda a, b: a - b,
    ast.Mult: lambda a, b: a * b,
    ast.Div: lambda a, b: a / b,
    ast.FloorDiv: lambda a, b: a // b,
    ast.Mod: lambda a, b: a % b,
    ast.Pow: lambda a, b: a**b,
}
_UNARY: dict[type[ast.unaryop], Callable[[float], float]] = {
    ast.UAdd: lambda a: +a,
    ast.USub: lambda a: -a,
}
_MAX_EXPONENT = 100
_MAX_LENGTH = 500


class CalculatorError(ValueError):
    pass


def evaluate(expression: str) -> float:
    """Evaluate an arithmetic expression. Raises `CalculatorError` on anything else."""
    if len(expression) > _MAX_LENGTH:
        raise CalculatorError("expression is too long")
    try:
        tree = ast.parse(expression, mode="eval")
    except SyntaxError as exc:
        raise CalculatorError(f"not an arithmetic expression: {expression!r}") from exc
    try:
        return _eval(tree.body)
    except ZeroDivisionError as exc:
        raise CalculatorError("division by zero") from exc


def _eval(node: ast.expr) -> float:
    match node:
        case ast.Constant(value=bool()):
            raise CalculatorError("booleans are not numbers")
        case ast.Constant(value=int() | float() as value):
            return value
        case ast.BinOp(left=left, op=op, right=right) if type(op) in _BINARY:
            lhs, rhs = _eval(left), _eval(right)
            if isinstance(op, ast.Pow) and abs(rhs) > _MAX_EXPONENT:
                raise CalculatorError("exponent is too large")
            return _BINARY[type(op)](lhs, rhs)
        case ast.UnaryOp(op=op, operand=operand) if type(op) in _UNARY:
            return _UNARY[type(op)](_eval(operand))
        case _:
            raise CalculatorError(f"unsupported syntax: {ast.dump(node)[:60]}")


def tidy(value: float) -> int | float:
    """Drop float noise: whole numbers become ints, others are rounded to 10 places."""
    rounded = round(value, 10)
    return int(rounded) if rounded == int(rounded) else rounded
