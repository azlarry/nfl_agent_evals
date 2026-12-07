"""Arithmetic with bounded AST complexity and no executable Python."""

import ast
import math
import operator

OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}


def calculate(expression: str) -> float:
    if len(expression) > 1000:
        raise ValueError("Expression exceeds 1000 characters")
    tree = ast.parse(expression, mode="eval")
    if len(list(ast.walk(tree))) > 100:
        raise ValueError("Expression exceeds 100 AST nodes")

    def visit(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            value = float(node.value)
        elif isinstance(node, ast.UnaryOp) and type(node.op) in OPS:
            value = OPS[type(node.op)](visit(node.operand))
        elif isinstance(node, ast.BinOp) and type(node.op) in OPS:
            left, right = visit(node.left), visit(node.right)
            if isinstance(node.op, ast.Pow) and abs(right) > 100:
                raise ValueError("Exponent exceeds 100")
            value = OPS[type(node.op)](left, right)
        else:
            raise ValueError("Only numeric arithmetic is allowed")
        if isinstance(value, complex) or not math.isfinite(value) or abs(value) > 1e100:
            raise ValueError("Result is non-finite or too large")
        return value

    try:
        return visit(tree.body)
    except (ArithmeticError, TypeError) as exc:
        raise ValueError("Invalid arithmetic") from exc
