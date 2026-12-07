import pytest

from agent_evals.calculator import calculate


@pytest.mark.parametrize(
    "expr,expected",
    [("2+3*4", 14), ("(10-2)/4", 2), ("-2**3", -8), ("5%2", 1), (".1+.2", 0.3)],
)
def test_arithmetic(expr, expected):
    assert calculate(expr) == pytest.approx(expected)


@pytest.mark.parametrize(
    "expr",
    [
        "x",
        "x.y",
        "__import__('os')",
        "sum([1])",
        "True",
        "[1]",
        "1/0",
        "2**10000",
        "1e999",
        "(-1)**.5",
        "'hi'",
        "1<<2",
        "1+" * 501 + "1",
    ],
)
def test_reject(expr):
    with pytest.raises((ValueError, SyntaxError)):
        calculate(expr)
